"""Pytest fixtures: a test DB (from docker-compose.test.yml) + an async client.

The test Postgres/MinIO are expected to be up (the Makefile starts them).
Connection details are overridable via env vars so this also works in CI.
"""

import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

# Point the app at the ephemeral test services BEFORE importing app modules.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5433/app_test",
)
os.environ.setdefault("S3_ENDPOINT_URL", "http://localhost:9100")
os.environ.setdefault("S3_ACCESS_KEY", "minioadmin")
os.environ.setdefault("S3_SECRET_KEY", "minioadmin")
os.environ.setdefault("S3_BUCKET", "csv-uploads-test")

import app.models  # noqa: E402,F401  (register metadata)
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402

TEST_DATABASE_URL = os.environ["DATABASE_URL"]

_engine = create_async_engine(TEST_DATABASE_URL, future=True, poolclass=NullPool)
_session_factory = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)

T = TypeVar("T")


def run_async(coro: Awaitable[T]) -> T:
    """Run an async coroutine to completion from synchronous test code."""
    return asyncio.run(coro)  # type: ignore


@pytest.fixture(autouse=True)
def _schema():
    async def _reset() -> None:
        async with _engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    run_async(_reset())
    yield


@pytest.fixture
def client():
    # Route DB access through the NullPool test engine so connections aren't
    # cached across the TestClient's per-request event loops (which would trip
    # asyncpg's "another operation is in progress").
    async def _override_get_db():
        async with _session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = _override_get_db
    with TestClient(fastapi_app) as c:
        yield c
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def db_exec() -> Callable[[Callable[[AsyncSession], Awaitable[T]]], T]:
    def _exec(fn: Callable[[AsyncSession], Awaitable[T]]) -> T:
        async def _run() -> T:
            async with _session_factory() as session:
                return await fn(session)

        return run_async(_run())

    return _exec



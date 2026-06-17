"""Pytest fixtures: a test DB (from docker-compose.test.yml) + a sync test client.

The test Postgres/MinIO are expected to be up (the Makefile starts them).
Connection details are overridable via env vars so this also works in CI.

Tests are plain (non-async) and drive the app through FastAPI's TestClient, so
`client.get(...)` / `client.post(...)` are instantaneous, blocking calls. The
app itself still runs on its async stack; the TestClient owns the event loop.
"""

import asyncio
import os
from collections.abc import Awaitable
from datetime import datetime, timedelta, timezone
from typing import Callable, TypeVar

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload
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
from app.models.conversation import Conversation  # noqa: E402
from app.models.csv_file import CsvFile  # noqa: E402
from app.models.message import Message  # noqa: E402
from app.services import storage  # noqa: E402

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
def client(monkeypatch):
    # Route DB access through the NullPool test engine so connections aren't
    # cached across the TestClient's per-request event loops (which would trip
    # asyncpg's "another operation is in progress").
    async def _override_get_db():
        async with _session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = _override_get_db
    # The streaming chat endpoint opens its own sessions outside Depends() via
    # db_session.new_session(); point that at the NullPool test factory too.
    import app.db.session as db_session

    monkeypatch.setattr(db_session, "new_session", lambda: _session_factory())
    with TestClient(fastapi_app) as c:
        yield c
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def mock_storage(monkeypatch):
    store: dict[str, bytes] = {}

    def _upload(key: str, body: bytes, content_type: str = "text/csv") -> None:
        store[key] = body

    def _download(key: str) -> bytes:
        if key not in store:
            raise KeyError(key)
        return store[key]

    def _delete(key: str) -> None:
        store.pop(key, None)

    monkeypatch.setattr(storage, "upload_csv", _upload)
    monkeypatch.setattr(storage, "upload_object", _upload)
    monkeypatch.setattr(storage, "download_object", _download)
    monkeypatch.setattr(storage, "delete_object", _delete)
    return store


@pytest.fixture
def db_exec() -> Callable[[Callable[[AsyncSession], Awaitable[T]]], T]:
    def _exec(fn: Callable[[AsyncSession], Awaitable[T]]) -> T:
        async def _run() -> T:
            async with _session_factory() as session:
                return await fn(session)

        return run_async(_run())

    return _exec


@pytest.fixture
def make_conversations(db_exec):
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def _make(n: int) -> list[Conversation]:
        async def _insert(session: AsyncSession) -> list[Conversation]:
            rows = [
                Conversation(
                    title=f"Conversation {i}",
                    created_at=base + timedelta(minutes=i),
                    updated_at=base + timedelta(minutes=i),
                )
                for i in range(n)
            ]
            session.add_all(rows)
            await session.commit()
            for row in rows:
                await session.refresh(row)
            # Detach so callers can read attributes after the session closes.
            session.expunge_all()
            return rows

        return db_exec(_insert)

    return _make


@pytest.fixture
def make_messages(db_exec):
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def _make(conversation_id, n: int) -> list[Message]:
        async def _insert(session: AsyncSession) -> list[Message]:
            conversation = await session.get(
                Conversation, conversation_id, options=[selectinload(Conversation.messages)]
            )
            assert conversation
            rows = [
                Message(
                    role="user" if i % 2 == 0 else "assistant",
                    content=f"Message {i}",
                    created_at=base + timedelta(minutes=i),
                )
                for i in range(n)
            ]
            conversation.messages.extend(rows)
            await session.commit()
            for row in rows:
                await session.refresh(row)
            session.expunge_all()
            return rows

        return db_exec(_insert)

    return _make


@pytest.fixture
def make_csv_files(db_exec):
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def _make(n: int) -> list[CsvFile]:
        async def _insert(session: AsyncSession) -> list[CsvFile]:
            rows = [
                CsvFile(
                    filename=f"file_{i}.csv",
                    s3_key=f"{i}/file_{i}.csv",
                    size_bytes=1000 + i,
                    row_count=i,
                    column_count=3,
                    uploaded_at=base + timedelta(minutes=i),
                )
                for i in range(n)
            ]
            session.add_all(rows)
            await session.commit()
            for row in rows:
                await session.refresh(row)
            session.expunge_all()
            return rows

        return db_exec(_insert)

    return _make

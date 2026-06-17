"""Async database engine and session factory."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

engine = create_async_engine(settings.database_url, echo=False, future=True)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async DB session."""
    async with AsyncSessionLocal() as session:
        yield session


def new_session() -> AsyncSession:
    """Open a standalone session outside the request/response cycle.

    Used by the streaming chat endpoint, whose generator runs after the route
    has returned (so the Depends()-injected session is already closed). Tests
    override this to bind to their NullPool engine.
    """
    return AsyncSessionLocal()

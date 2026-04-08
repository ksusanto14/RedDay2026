"""
SQLAlchemy async session factory for ACE.

Usage:
    from packages.db.session import async_session_factory, get_db

    # In FastAPI dependency:
    async def get_db() -> AsyncGenerator[AsyncSession, None]:
        async with async_session_factory() as session:
            yield session
"""
from collections.abc import AsyncGenerator
from typing import Optional

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from packages.shared.logging import get_logger

log = get_logger(__name__)

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None


def init_engine(database_url: str, echo: bool = False) -> AsyncEngine:
    """
    Initialize the async SQLAlchemy engine.
    Call once at application startup.
    """
    global _engine, _session_factory

    kwargs: dict[str, object] = {"echo": echo}
    if "sqlite" not in database_url:
        # Connection pool settings (PostgreSQL only — SQLite uses NullPool)
        kwargs.update(pool_size=5, max_overflow=10, pool_pre_ping=True, pool_recycle=3600)

    _engine = create_async_engine(database_url, **kwargs)

    _session_factory = async_sessionmaker(
        bind=_engine,
        class_=AsyncSession,
        expire_on_commit=False,       # avoid lazy-load errors after commit
        autoflush=False,
        autocommit=False,
    )

    log.info("db_engine_initialized", url=_redact_url(database_url))
    return _engine


def get_engine() -> AsyncEngine:
    if _engine is None:
        raise RuntimeError("Database engine not initialized. Call init_engine() first.")
    return _engine


def async_session_factory() -> AsyncSession:
    if _session_factory is None:
        raise RuntimeError("Session factory not initialized. Call init_engine() first.")
    return _session_factory()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields a database session per request."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def dispose_engine() -> None:
    """Dispose the engine connection pool. Call at application shutdown."""
    global _engine, _session_factory
    if _engine:
        await _engine.dispose()
        _engine = None
        _session_factory = None
        log.info("db_engine_disposed")


def _redact_url(url: str) -> str:
    """Remove credentials from a DB URL for safe logging."""
    try:
        from urllib.parse import urlparse, urlunparse
        parsed = urlparse(url)
        redacted = parsed._replace(netloc=f"***:***@{parsed.hostname}:{parsed.port}")
        return urlunparse(redacted)
    except Exception:
        return "***"

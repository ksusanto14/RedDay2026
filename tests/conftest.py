"""
Shared test fixtures for ACE.

Unit tests use:
  - SQLite in-memory database (via aiosqlite)
  - fakeredis (in-memory Redis)
  - FastAPI TestClient (no real server)
"""
import os
import uuid
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

# Force test environment before any app imports
os.environ["APP_ENV"] = "development"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"

from packages.db.models.base import Base


# ── In-memory SQLite database ────────────────────────────────────────────────

@pytest_asyncio.fixture
async def db_engine():
    """Create a fresh in-memory SQLite engine for each test."""
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        echo=False,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional DB session that rolls back after each test."""
    session_factory = async_sessionmaker(bind=db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()


# ── Fake Redis ────────────────────────────────────────────────────────────────

@pytest.fixture
def fake_redis():
    """In-memory Redis client for unit tests."""
    import fakeredis.aioredis

    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture
def cache_service(fake_redis):
    """CacheService wired to fakeredis."""
    from packages.shared.cache import CacheService

    return CacheService(fake_redis)


# ── FastAPI test client (Sprint 1: no DB) ────────────────────────────────────

@pytest_asyncio.fixture
async def client(cache_service) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP client — cache only, no DB session override."""
    from apps.api.main import create_app

    app = create_app()
    app.state.cache = cache_service

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ── FastAPI test client with DB (Sprint 2: auth endpoints need DB) ───────────

@pytest_asyncio.fixture
async def auth_client(db_engine, cache_service) -> AsyncGenerator[AsyncClient, None]:
    """
    Async HTTP client wired to the in-memory SQLite DB and fakeredis.
    Use this for testing auth, user, and any DB-dependent endpoints.
    """
    from apps.api.main import create_app
    from packages.db import session as db_module

    session_factory = async_sessionmaker(bind=db_engine, expire_on_commit=False)

    app = create_app()
    app.state.cache = cache_service

    # Override the get_db dependency to use our test DB
    async def _test_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    from packages.db.session import get_db
    app.dependency_overrides[get_db] = _test_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ── Helper: register and get tokens ──────────────────────────────────────────

async def register_user(
    client: AsyncClient,
    email: str = "test@example.com",
    password: str = "TestPass123",
    display_name: str = "Test User",
) -> dict:
    """Helper to register a user and return the full response body."""
    resp = await client.post("/v1/auth/register", json={
        "email": email,
        "password": password,
        "display_name": display_name,
    })
    return resp.json()


def auth_header(access_token: str) -> dict[str, str]:
    """Build Authorization header dict from an access token."""
    return {"Authorization": f"Bearer {access_token}"}

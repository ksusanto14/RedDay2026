"""
ACE — Adaptive Curriculum Engine
FastAPI application entrypoint.

Sprint 1 deliverables (US-005):
  - /health endpoint with dependency status
  - Structured JSON logging
  - RFC 7807 error responses
  - CORS configured
  - OpenAPI docs (disabled in production)
"""
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.api.config import get_settings
from apps.api.middleware.errors import register_error_handlers
from apps.api.middleware.logging import RequestLoggingMiddleware
from apps.api.routers import (
    adaptive, admin, analytics, assessments, auth, curriculum, gdpr, gdpr_erasure,
    health, instructor, lessons, profile, qa, sandbox, sessions, users,
)
from packages.shared.logging import configure_logging


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage startup and shutdown of long-lived resources."""
    settings = get_settings()
    configure_logging(level=settings.log_level, json_output=settings.json_logs)

    import structlog
    log = structlog.get_logger(__name__)
    log.info("ace_starting", version=settings.app_version, env=settings.app_env)

    # ── Database ──────────────────────────────────────────────────────────────
    try:
        from packages.db.session import init_engine, get_engine
        engine = init_engine(settings.database_url, echo=False)

        # Auto-create tables for SQLite (skip for PostgreSQL — use Alembic)
        if "sqlite" in settings.database_url:
            from packages.db.models.base import Base
            import packages.db.models  # noqa: F401 — register all models
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            log.info("db_tables_created", driver="sqlite")

        log.info("db_ready")
    except Exception as exc:
        log.warning("db_init_skipped", reason=str(exc))

    # ── Redis / Cache ─────────────────────────────────────────────────────────
    try:
        from packages.shared.cache import CacheService, create_redis_client
        redis_client = await create_redis_client(settings.redis_url)
        await redis_client.ping()
        app.state.cache = CacheService(redis_client)
        log.info("redis_ready")
    except Exception as exc:
        log.warning("redis_unavailable_using_fakeredis", reason=str(exc))
        try:
            import fakeredis.aioredis
            from packages.shared.cache import CacheService
            fake_client = fakeredis.aioredis.FakeRedis(decode_responses=True)
            app.state.cache = CacheService(fake_client)
            log.info("fakeredis_ready")
        except ImportError:
            log.warning("no_cache_available")
            app.state.cache = None

    log.info("ace_started")

    yield  # ← application is running

    # ── Shutdown ──────────────────────────────────────────────────────────────
    log.info("ace_shutting_down")
    try:
        from packages.db.session import dispose_engine
        await dispose_engine()
    except Exception:
        pass

    if app.state.cache and app.state.cache._client:
        await app.state.cache._client.aclose()

    log.info("ace_stopped")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="ACE — Adaptive Curriculum Engine",
        description=(
            "Multi-agent orchestration platform that generates personalized "
            "learning curricula and adapts in real time based on learner performance."
        ),
        version=settings.app_version,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
        lifespan=lifespan,
    )

    # ── Middleware (applied in reverse order — last added = outermost) ────────
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Error handlers ────────────────────────────────────────────────────────
    register_error_handlers(app)

    # ── Routers ───────────────────────────────────────────────────────────────
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(sessions.router)
    app.include_router(profile.router)
    app.include_router(curriculum.router)
    app.include_router(lessons.router)
    app.include_router(assessments.router)
    app.include_router(qa.router)
    app.include_router(gdpr.router)
    app.include_router(sandbox.router)
    app.include_router(adaptive.router)
    app.include_router(instructor.router)
    app.include_router(admin.router)
    app.include_router(analytics.router)
    app.include_router(gdpr_erasure.router)

    return app


app = create_app()

"""
Health check router — US-005.

GET /health  →  service status, version, and dependency health
"""
from typing import Any

import structlog
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

log = structlog.get_logger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health", summary="Health check")
async def health(request: Request) -> JSONResponse:
    """
    Returns the health of the ACE API and its critical dependencies.

    - **status**: overall status (`ok` | `degraded` | `error`)
    - **version**: running application version
    - **services**: per-dependency health checks
    """
    from apps.api.config import get_settings

    settings = get_settings()
    services: dict[str, Any] = {}

    # ── Database check ────────────────────────────────────────────────────────
    try:
        from packages.db.session import get_engine
        from sqlalchemy import text

        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        services["database"] = {"status": "ok"}
    except RuntimeError:
        # Engine not initialized (test environment without DB)
        services["database"] = {"status": "not_initialized"}
    except Exception as exc:
        log.warning("health_db_check_failed", error=str(exc))
        services["database"] = {"status": "error", "detail": str(exc)}

    # ── Redis check ───────────────────────────────────────────────────────────
    try:
        cache = request.app.state.cache
        reachable = await cache.ping()
        services["redis"] = {"status": "ok" if reachable else "error"}
    except AttributeError:
        # cache not attached in test environment
        services["redis"] = {"status": "not_initialized"}
    except Exception as exc:
        log.warning("health_redis_check_failed", error=str(exc))
        services["redis"] = {"status": "error", "detail": str(exc)}

    # ── Determine overall status ──────────────────────────────────────────────
    error_statuses = {s["status"] for s in services.values() if s["status"] == "error"}
    overall = "error" if error_statuses else "ok"

    body = {
        "status": overall,
        "version": settings.app_version,
        "environment": settings.app_env,
        "services": services,
    }

    status_code = 200 if overall == "ok" else 503
    return JSONResponse(content=body, status_code=status_code)

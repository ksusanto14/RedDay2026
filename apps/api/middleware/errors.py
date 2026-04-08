"""
Global error handlers that emit RFC 7807 Problem Detail responses.

Reference: https://www.rfc-editor.org/rfc/rfc7807
"""
import json
from typing import Any

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

log = structlog.get_logger(__name__)


def _make_serializable(obj: Any) -> Any:
    """Recursively convert non-serializable objects to strings."""
    try:
        json.dumps(obj)
        return obj
    except (TypeError, ValueError):
        if isinstance(obj, dict):
            return {k: _make_serializable(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_make_serializable(v) for v in obj]
        return str(obj)


def _problem(
    status_code: int,
    title: str,
    detail: str,
    *,
    instance: str | None = None,
    **extra: object,
) -> dict[str, object]:
    body: dict[str, object] = {
        "type": f"https://ace.app/errors/{title.lower().replace(' ', '-')}",
        "title": title,
        "status": status_code,
        "detail": detail,
    }
    if instance:
        body["instance"] = instance
    body.update(extra)
    return body


def register_error_handlers(app: FastAPI) -> None:
    """Attach all global exception handlers to the FastAPI app."""

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        log.warning(
            "validation_error",
            path=request.url.path,
            errors=exc.errors(),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_problem(
                422,
                "Validation Error",
                "One or more request fields failed validation.",
                errors=_make_serializable(exc.errors()),
                instance=str(request.url),
            ),
            media_type="application/problem+json",
        )

    @app.exception_handler(PermissionError)
    async def permission_error_handler(
        request: Request, exc: PermissionError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=_problem(403, "Forbidden", str(exc)),
            media_type="application/problem+json",
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        log.error(
            "unhandled_exception",
            path=request.url.path,
            exc_type=type(exc).__name__,
            exc_msg=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_problem(
                500,
                "Internal Server Error",
                "An unexpected error occurred. Our team has been notified.",
            ),
            media_type="application/problem+json",
        )

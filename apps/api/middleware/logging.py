"""
Request logging middleware.
Injects a trace_id into every request and logs method, path, status, and latency.
"""
import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

log = structlog.get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: object) -> Response:
        trace_id = str(uuid.uuid4())

        # Bind trace_id for the duration of this request
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(trace_id=trace_id)

        start = time.perf_counter()
        try:
            response: Response = await call_next(request)  # type: ignore[arg-type]
        except Exception as exc:
            log.error(
                "request_unhandled_exception",
                method=request.method,
                path=request.url.path,
                error=str(exc),
            )
            raise

        latency_ms = round((time.perf_counter() - start) * 1000, 2)

        log.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            latency_ms=latency_ms,
        )

        # Surface trace_id in response header for client-side correlation
        response.headers["X-Trace-Id"] = trace_id
        return response

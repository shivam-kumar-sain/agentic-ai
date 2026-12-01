"""HTTP middleware stack.

Order (outermost -> innermost):
    RequestID -> SecurityHeaders -> CORS -> TrustedHost -> RateLimit
    -> RequestSizeLimit -> RequestTimeout -> RequestLogging -> router
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src.core.cache import CacheService
from src.core.config import Settings
from src.core.context import (
    reset_request_id,
    reset_user_id,
    set_request_id,
    set_user_id,
)
from src.core.exceptions import RateLimitError
from src.core.logging import get_logger
from src.core.rate_limit import RateLimiter
from src.schemas.common import error_payload

logger = get_logger(__name__)

CallNext = Callable[[Request], Awaitable[Response]]


def _client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Assign a correlation id to each request and echo it in the response."""

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if incoming and len(incoming) <= 64 else uuid.uuid4().hex
        request.state.request_id = request_id
        request_id_token = set_request_id(request_id)
        user_id_token = set_user_id(None)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            reset_user_id(user_id_token)
            reset_request_id(request_id_token)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add defensive HTTP response headers."""

    def __init__(self, app, *, production: bool = False) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self._production = production

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        response = await call_next(request)
        headers = response.headers
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", "DENY")
        headers.setdefault("Referrer-Policy", "no-referrer")
        headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if self._production:
            headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        path = request.url.path
        if not path.startswith(("/docs", "/redoc", "/openapi.json")):
            headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log request metadata (never bodies, headers or credentials)."""

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.perf_counter() - started) * 1000
            logger.exception(
                "HTTP request failed: %s %s (%.2fms)",
                request.method,
                request.url.path,
                duration_ms,
            )
            raise
        duration_ms = (time.perf_counter() - started) * 1000
        user_id = getattr(request.state, "user_id", None)
        user_id_token = set_user_id(user_id) if user_id else None
        try:
            logger.info(
                "HTTP %s %s -> %s (%.2fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
        finally:
            if user_id_token is not None:
                reset_user_id(user_id_token)
        response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-client fixed-window rate limiting for API routes."""

    def __init__(
        self,
        app,
        *,
        limiter: RateLimiter,
        exempt_paths: tuple[str, ...] = ("/health", "/ready"),
    ) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self._limiter = limiter
        self._exempt_paths = exempt_paths

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        path = request.url.path
        if request.method == "OPTIONS" or path in self._exempt_paths:
            return await call_next(request)
        if not path.startswith("/api/"):
            return await call_next(request)

        result = await self._limiter.check(_client_ip(request))
        headers = {
            "X-RateLimit-Limit": str(result.limit),
            "X-RateLimit-Remaining": str(result.remaining),
            "X-RateLimit-Window": str(result.window_seconds),
        }
        if not result.allowed:
            error = RateLimitError()
            return JSONResponse(
                status_code=error.status_code,
                content=error_payload(
                    message=error.message,
                    code=error.code,
                    request=request,
                ),
                headers={**headers, "Retry-After": str(result.window_seconds)},
            )
        response = await call_next(request)
        for key, value in headers.items():
            response.headers.setdefault(key, value)
        return response


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests whose declared body exceeds the configured limit."""

    def __init__(self, app, *, max_bytes: int) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self._max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                length = int(content_length)
            except ValueError:
                length = 0
            if length > self._max_bytes:
                return JSONResponse(
                    status_code=413,
                    content=error_payload(
                        message="Request body is too large",
                        code="payload_too_large",
                        request=request,
                    ),
                )
        return await call_next(request)


class RequestTimeoutMiddleware(BaseHTTPMiddleware):
    """Bound request processing time (streaming endpoints are exempt)."""

    def __init__(self, app, *, seconds: float) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self._seconds = seconds

    async def dispatch(self, request: Request, call_next: CallNext) -> Response:
        if self._seconds <= 0 or request.url.path.endswith("/stream"):
            return await call_next(request)
        try:
            async with asyncio.timeout(self._seconds):
                return await call_next(request)
        except TimeoutError:
            logger.warning(
                "Request timed out: %s %s", request.method, request.url.path
            )
            return JSONResponse(
                status_code=504,
                content=error_payload(
                    message="Request timed out",
                    code="request_timeout",
                    request=request,
                ),
            )


class Middleware:
    """Configure the middleware stack for an application instance."""

    def __init__(self, app, settings: Settings, cache: CacheService) -> None:  # type: ignore[no-untyped-def]
        self.app = app
        self.settings = settings
        self.cache = cache

    def register_middleware(self) -> None:
        app = self.app
        settings = self.settings

        app.add_middleware(RequestLoggingMiddleware)
        if settings.request_timeout_seconds > 0:
            app.add_middleware(
                RequestTimeoutMiddleware, seconds=settings.request_timeout_seconds
            )
        app.add_middleware(
            RequestSizeLimitMiddleware, max_bytes=settings.max_request_size_bytes
        )
        if settings.rate_limit_enabled:
            app.add_middleware(
                RateLimitMiddleware,
                limiter=RateLimiter(self.cache, settings),
            )
        if settings.trusted_hosts_list:
            app.add_middleware(
                TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts_list
            )
        origins = settings.cors_origins_list
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials="*" not in origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
            expose_headers=["X-Request-ID", "X-Process-Time-Ms", "X-RateLimit-Remaining"],
            max_age=600,
        )
        app.add_middleware(
            SecurityHeadersMiddleware, production=settings.is_production
        )
        app.add_middleware(RequestIDMiddleware)

    # Backwards compatible alias for the original skeleton class.
    def register(self) -> None:
        self.register_middleware()

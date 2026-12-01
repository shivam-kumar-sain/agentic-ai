"""Registration of global exception handlers.

All errors share the same envelope and never leak internal details such as
stack traces or database statements to API clients.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.core.exceptions import AppError, ConflictError
from src.core.logging import get_logger
from src.schemas.common import error_payload

HTTP_ERROR_CODES: dict[int, str] = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "validation_error",
    429: "rate_limit_exceeded",
}


class ExceptionHandler:
    """Register application exception handlers on a FastAPI instance."""

    def __init__(self, app: FastAPI):
        self.app = app
        self.logger = get_logger(self.__class__.__name__)
        self.register_exception_handlers()

    def register_exception_handlers(self) -> None:
        @self.app.exception_handler(AppError)
        async def app_exception_handler(request: Request, exc: AppError) -> JSONResponse:
            if exc.status_code >= 500:
                self.logger.exception(
                    "Application error: %s %s", request.method, request.url.path
                )
            else:
                self.logger.warning(
                    "Request failed: %s %s -> %s",
                    request.method,
                    request.url.path,
                    exc.code,
                )
            return JSONResponse(
                status_code=exc.status_code,
                content=error_payload(
                    message=exc.message,
                    code=exc.code,
                    request=request,
                    details=exc.details,
                ),
            )

        @self.app.exception_handler(RequestValidationError)
        async def validation_exception_handler(
            request: Request, exc: RequestValidationError
        ) -> JSONResponse:
            self.logger.warning(
                "Validation error: %s %s", request.method, request.url.path
            )
            try:
                details = jsonable_encoder(exc.errors())
            except Exception:  # pragma: no cover - defensive serialization
                details = [{"msg": str(error)} for error in exc.errors()]
            return JSONResponse(
                status_code=422,
                content=error_payload(
                    message="Request validation failed",
                    code="validation_error",
                    request=request,
                    details=details,
                ),
            )

        @self.app.exception_handler(StarletteHTTPException)
        async def http_exception_handler(
            request: Request, exc: StarletteHTTPException
        ) -> JSONResponse:
            code = HTTP_ERROR_CODES.get(exc.status_code, "http_error")
            return JSONResponse(
                status_code=exc.status_code,
                content=error_payload(
                    message=str(exc.detail),
                    code=code,
                    request=request,
                ),
                headers=exc.headers,
            )

        @self.app.exception_handler(IntegrityError)
        async def integrity_error_handler(
            request: Request, exc: IntegrityError
        ) -> JSONResponse:
            self.logger.warning(
                "Database integrity error: %s %s", request.method, request.url.path
            )
            conflict = ConflictError("The request conflicts with existing data")
            return JSONResponse(
                status_code=conflict.status_code,
                content=error_payload(
                    message=conflict.message,
                    code=conflict.code,
                    request=request,
                ),
            )

        @self.app.exception_handler(SQLAlchemyError)
        async def sqlalchemy_exception_handler(
            request: Request, exc: SQLAlchemyError
        ) -> JSONResponse:
            self.logger.exception(
                "Database error: %s %s", request.method, request.url.path
            )
            return JSONResponse(
                status_code=503,
                content=error_payload(
                    message="Database is temporarily unavailable",
                    code="database_error",
                    request=request,
                ),
            )

        @self.app.exception_handler(Exception)
        async def global_exception_handler(
            request: Request, exc: Exception
        ) -> JSONResponse:
            self.logger.exception(
                "Unhandled exception: %s %s", request.method, request.url.path
            )
            return JSONResponse(
                status_code=500,
                content=error_payload(
                    message="Internal server error",
                    code="internal_error",
                    request=request,
                ),
            )


def register_exception_handlers(app: FastAPI) -> ExceptionHandler:
    """Convenience function used by the application factory."""
    return ExceptionHandler(app)

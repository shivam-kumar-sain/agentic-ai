"""Domain exceptions and their HTTP mapping."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base class for all application errors handled by the API layer."""

    status_code: int = 400
    code: str = "application_error"
    default_message: str = "Application error"

    def __init__(
        self,
        message: str | None = None,
        *,
        details: Any = None,
        status_code: int | None = None,
        code: str | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.details = details
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        super().__init__(self.message)


class AuthenticationError(AppError):
    status_code = 401
    code = "authentication_error"
    default_message = "Authentication required"


class InvalidCredentialsError(AuthenticationError):
    code = "invalid_credentials"
    default_message = "Invalid email or password"


class TokenError(AuthenticationError):
    code = "invalid_token"
    default_message = "Invalid or expired token"


class TokenExpiredError(TokenError):
    code = "token_expired"
    default_message = "Token has expired"


class AuthorizationError(AppError):
    status_code = 403
    code = "authorization_error"
    default_message = "You are not allowed to perform this action"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    default_message = "Resource not found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    default_message = "Resource already exists"


class AppValidationError(AppError):
    status_code = 422
    code = "validation_error"
    default_message = "Validation failed"


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "payload_too_large"
    default_message = "Request payload is too large"


class RateLimitError(AppError):
    status_code = 429
    code = "rate_limit_exceeded"
    default_message = "Too many requests"


class ExternalServiceError(AppError):
    status_code = 502
    code = "external_service_error"
    default_message = "External service failed"


class LLMProviderError(ExternalServiceError):
    code = "llm_provider_error"
    default_message = "The language model provider request failed"


class AgentExecutionError(AppError):
    status_code = 500
    code = "agent_execution_error"
    default_message = "Agent execution failed"


class DatabaseError(AppError):
    status_code = 503
    code = "database_error"
    default_message = "Database is temporarily unavailable"


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "service_unavailable"
    default_message = "Service is unavailable"

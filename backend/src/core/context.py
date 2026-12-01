"""Request-scoped context used for log correlation."""

from __future__ import annotations

from contextvars import ContextVar, Token

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_user_id: ContextVar[str | None] = ContextVar("user_id", default=None)


def set_request_id(request_id: str) -> Token[str | None]:
    return _request_id.set(request_id)


def set_user_id(user_id: str | None) -> Token[str | None]:
    return _user_id.set(user_id)


def reset_request_id(token: Token[str | None]) -> None:
    _request_id.reset(token)


def reset_user_id(token: Token[str | None]) -> None:
    _user_id.reset(token)


def get_request_id() -> str | None:
    return _request_id.get()


def get_user_id() -> str | None:
    return _user_id.get()

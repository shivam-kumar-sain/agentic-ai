"""Shared API schemas and response helpers."""

from __future__ import annotations

import math
from typing import Any, Generic, TypeVar

from fastapi import Request
from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int

    @classmethod
    def build(cls, *, page: int, page_size: int, total: int) -> PaginationMeta:
        return cls(
            page=page,
            page_size=page_size,
            total=total,
            total_pages=math.ceil(total / page_size) if page_size else 0,
        )


class ErrorDetail(BaseModel):
    code: str
    details: Any | None = None


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    message: str = "OK"
    data: T | None = None
    error: ErrorDetail | None = None
    request_id: str | None = None
    pagination: PaginationMeta | None = None


def _request_id(request: Request | None) -> str | None:
    if request is None:
        return None
    return getattr(request.state, "request_id", None)


def success_payload(
    data: Any = None,
    *,
    message: str = "OK",
    request: Request | None = None,
    pagination: PaginationMeta | dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the standard success envelope."""
    payload: dict[str, Any] = {
        "success": True,
        "message": message,
        "data": data,
        "error": None,
        "request_id": _request_id(request),
    }
    if pagination is not None:
        payload["pagination"] = (
            pagination.model_dump() if isinstance(pagination, PaginationMeta) else pagination
        )
    return payload


def error_payload(
    *,
    message: str,
    code: str,
    request: Request | None = None,
    details: Any = None,
) -> dict[str, Any]:
    """Build the standard error envelope."""
    return {
        "success": False,
        "message": message,
        "data": None,
        "error": {"code": code, "details": details},
        "request_id": _request_id(request),
    }


class MessageResponse(BaseModel):
    message: str = Field(default="OK")

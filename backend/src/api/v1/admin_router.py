"""Administrator-only endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request

from src.api.deps import (
    PageParams,
    get_admin_service,
    get_current_admin,
    pagination,
)
from src.models.user import User
from src.schemas.admin import AuditLogPublic, UserStatusUpdate
from src.schemas.auth import UserPublic
from src.schemas.common import PaginationMeta, success_payload
from src.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/users")
async def list_users(
    request: Request,
    page: PageParams = Depends(pagination),
    admin: User = Depends(get_current_admin),
    service: AdminService = Depends(get_admin_service),
) -> dict:
    users = await service.list_users(offset=page.offset, limit=page.page_size)
    total = await service.count_users()
    return success_payload(
        data=[UserPublic.model_validate(user).model_dump(mode="json") for user in users],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


@router.patch("/users/{user_id}/status")
async def set_user_status(
    user_id: uuid.UUID,
    payload: UserStatusUpdate,
    request: Request,
    admin: User = Depends(get_current_admin),
    service: AdminService = Depends(get_admin_service),
) -> dict:
    user = await service.set_user_active(
        actor=admin, user_id=user_id, is_active=payload.is_active
    )
    return success_payload(
        data=UserPublic.model_validate(user).model_dump(mode="json"),
        message="User status updated",
        request=request,
    )


@router.get("/audit-logs")
async def list_audit_logs(
    request: Request,
    page: PageParams = Depends(pagination),
    admin: User = Depends(get_current_admin),
    service: AdminService = Depends(get_admin_service),
) -> dict:
    logs = await service.list_audit_logs(offset=page.offset, limit=page.page_size)
    total = await service.count_audit_logs()
    return success_payload(
        data=[
            AuditLogPublic.model_validate(log).model_dump(mode="json") for log in logs
        ],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )

"""Usage reporting endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request

from src.api.deps import get_current_user, get_usage_service
from src.models.user import User
from src.schemas.common import success_payload
from src.services.usage_service import UsageService

router = APIRouter(prefix="/usage", tags=["Usage"])


@router.get("/summary")
async def usage_summary(
    request: Request,
    since: datetime | None = Query(default=None),
    user: User = Depends(get_current_user),
    service: UsageService = Depends(get_usage_service),
) -> dict:
    summary = await service.summary(user_id=user.id, since=since)
    return success_payload(data=summary, request=request)

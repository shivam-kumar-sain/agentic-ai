"""Long-term memory endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status

from src.api.deps import PageParams, get_current_user, get_memory_service, pagination
from src.models.user import User
from src.schemas.common import PaginationMeta, success_payload
from src.schemas.memory import MemoryCreate, MemoryPublic, MemoryUpdate
from src.services.memory_service import MemoryService

router = APIRouter(prefix="/memories", tags=["Memory"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_memory(
    payload: MemoryCreate,
    request: Request,
    user: User = Depends(get_current_user),
    service: MemoryService = Depends(get_memory_service),
) -> dict:
    memory = await service.create(user.id, payload)
    return success_payload(
        data=MemoryPublic.model_validate(memory).model_dump(mode="json"),
        message="Memory created",
        request=request,
    )


@router.get("")
async def list_memories(
    request: Request,
    page: PageParams = Depends(pagination),
    user: User = Depends(get_current_user),
    service: MemoryService = Depends(get_memory_service),
) -> dict:
    memories = await service.list(
        user.id, offset=page.offset, limit=page.page_size
    )
    total = await service.count(user.id)
    return success_payload(
        data=[
            MemoryPublic.model_validate(memory).model_dump(mode="json")
            for memory in memories
        ],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


@router.get("/{memory_id}")
async def get_memory(
    memory_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: MemoryService = Depends(get_memory_service),
) -> dict:
    memory = await service.get(user.id, memory_id)
    return success_payload(
        data=MemoryPublic.model_validate(memory).model_dump(mode="json"),
        request=request,
    )


@router.patch("/{memory_id}")
async def update_memory(
    memory_id: uuid.UUID,
    payload: MemoryUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    service: MemoryService = Depends(get_memory_service),
) -> dict:
    memory = await service.update(user.id, memory_id, payload)
    return success_payload(
        data=MemoryPublic.model_validate(memory).model_dump(mode="json"),
        message="Memory updated",
        request=request,
    )


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: MemoryService = Depends(get_memory_service),
) -> dict:
    await service.delete(user.id, memory_id)
    return success_payload(message="Memory deleted", request=request)

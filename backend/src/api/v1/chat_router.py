"""Conversation, message and streaming chat endpoints."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse

from src.api.deps import PageParams, get_chat_service, get_current_user, pagination
from src.core.logging import get_logger
from src.models.user import User
from src.schemas.chat import (
    ChatResponse,
    ConversationCreate,
    ConversationPublic,
    ConversationUpdate,
    MessageCreate,
    MessagePublic,
)
from src.schemas.common import PaginationMeta, success_payload
from src.services.chat_service import ChatService

logger = get_logger(__name__)
router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post(
    "/conversations", status_code=status.HTTP_201_CREATED
)
async def create_conversation(
    payload: ConversationCreate,
    request: Request,
    user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    conversation = await service.create_conversation(user.id, payload)
    return success_payload(
        data=ConversationPublic.model_validate(conversation).model_dump(mode="json"),
        message="Conversation created",
        request=request,
    )


@router.get("/conversations")
async def list_conversations(
    request: Request,
    include_archived: bool = Query(default=False),
    page: PageParams = Depends(pagination),
    user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    conversations = await service.list_conversations(
        user.id,
        offset=page.offset,
        limit=page.page_size,
        include_archived=include_archived,
    )
    total = await service.count_conversations(
        user.id, include_archived=include_archived
    )
    return success_payload(
        data=[
            ConversationPublic.model_validate(conversation).model_dump(mode="json")
            for conversation in conversations
        ],
        message="Conversations retrieved",
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    conversation = await service.get_conversation(user.id, conversation_id)
    return success_payload(
        data=ConversationPublic.model_validate(conversation).model_dump(mode="json"),
        request=request,
    )


@router.patch("/conversations/{conversation_id}")
async def update_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    conversation = await service.update_conversation(
        user.id, conversation_id, payload
    )
    return success_payload(
        data=ConversationPublic.model_validate(conversation).model_dump(mode="json"),
        message="Conversation updated",
        request=request,
    )


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    await service.delete_conversation(user.id, conversation_id)
    return success_payload(message="Conversation deleted", request=request)


@router.get("/conversations/{conversation_id}/messages")
async def list_messages(
    conversation_id: uuid.UUID,
    request: Request,
    page: PageParams = Depends(pagination),
    user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    messages = await service.list_messages(
        user.id,
        conversation_id,
        offset=page.offset,
        limit=page.page_size,
    )
    total = await service.count_messages(user.id, conversation_id)
    return success_payload(
        data=[
            MessagePublic.model_validate(message).model_dump(mode="json")
            for message in messages
        ],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    request: Request,
    user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> dict:
    result: ChatResponse = await service.send_message(
        user.id, conversation_id, payload
    )
    return success_payload(
        data=result.model_dump(mode="json"),
        message="Message processed",
        request=request,
    )


@router.post("/conversations/{conversation_id}/messages/stream")
async def stream_message(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    request: Request,
    user: User = Depends(get_current_user),
    service: ChatService = Depends(get_chat_service),
) -> StreamingResponse:
    context = await service.prepare_stream(user.id, conversation_id, payload)

    async def event_generator() -> AsyncIterator[str]:
        try:
            async for event in service.stream_events(context, request):
                data = json.dumps(event.data, ensure_ascii=False, default=str)
                yield f"event: {event.event}\ndata: {data}\n\n"
        except Exception:
            logger.exception("SSE stream failed")
            error = json.dumps(
                {"message": "The stream terminated unexpectedly"}, ensure_ascii=False
            )
            yield f"event: error\ndata: {error}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

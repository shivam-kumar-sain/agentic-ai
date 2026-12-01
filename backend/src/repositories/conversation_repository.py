"""Conversation and message persistence."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select, update

from src.models.conversation import Conversation, Message
from src.repositories.base import BaseRepository


class ConversationRepository(BaseRepository[Conversation]):
    model = Conversation

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        title: str,
        agent_id: uuid.UUID | None = None,
        knowledge_base_id: uuid.UUID | None = None,
        model: str | None = None,
    ) -> Conversation:
        conversation = Conversation(
            user_id=user_id,
            title=title,
            agent_id=agent_id,
            knowledge_base_id=knowledge_base_id,
            model=model,
        )
        return await self.add(conversation)

    async def get_for_user(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> Conversation | None:
        result = await self.session.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        *,
        user_id: uuid.UUID,
        offset: int,
        limit: int,
        include_archived: bool = False,
    ) -> list[Conversation]:
        stmt = select(Conversation).where(Conversation.user_id == user_id)
        if not include_archived:
            stmt = stmt.where(Conversation.is_archived.is_(False))
        stmt = stmt.order_by(Conversation.updated_at.desc()).offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_for_user(
        self, user_id: uuid.UUID, *, include_archived: bool = False
    ) -> int:
        stmt = select(func.count()).select_from(Conversation).where(
            Conversation.user_id == user_id
        )
        if not include_archived:
            stmt = stmt.where(Conversation.is_archived.is_(False))
        return int(await self.session.scalar(stmt) or 0)

    async def touch(self, conversation: Conversation) -> None:
        conversation.updated_at = datetime.now(UTC)
        await self.session.flush()


class MessageRepository(BaseRepository[Message]):
    model = Message

    async def create(
        self,
        *,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        status: str = "completed",
        citations: list[dict[str, Any]] | None = None,
        tool_calls: list[dict[str, Any]] | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        latency_ms: int = 0,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            status=status,
            citations=citations,
            tool_calls=tool_calls,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
        )
        return await self.add(message)

    async def get_for_user(
        self, message_id: uuid.UUID, user_id: uuid.UUID
    ) -> Message | None:
        result = await self.session.execute(
            select(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(Message.id == message_id, Conversation.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_for_conversation(
        self, conversation_id: uuid.UUID, *, offset: int, limit: int
    ) -> list[Message]:
        result = await self.session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_for_conversation(self, conversation_id: uuid.UUID) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(Message)
                .where(Message.conversation_id == conversation_id)
            )
            or 0
        )

    async def recent_for_prompt(
        self, conversation_id: uuid.UUID, *, limit: int
    ) -> list[Message]:
        result = await self.session.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.role.in_(["user", "assistant"]),
                Message.status.in_(["completed", "stopped"]),
                Message.content != "",
            )
            .order_by(Message.created_at.desc())
            .limit(limit)
        )
        messages = list(result.scalars().all())
        messages.reverse()
        return messages

    async def finish(
        self,
        message_id: uuid.UUID,
        *,
        content: str,
        status: str,
        citations: list[dict[str, Any]] | None = None,
        tool_calls: list[dict[str, Any]] | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        latency_ms: int = 0,
    ) -> None:
        await self.session.execute(
            update(Message)
            .where(Message.id == message_id)
            .values(
                content=content,
                status=status,
                citations=citations,
                tool_calls=tool_calls,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                latency_ms=latency_ms,
            )
        )
        await self.session.flush()

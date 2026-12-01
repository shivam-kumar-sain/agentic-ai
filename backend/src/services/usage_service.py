"""Usage tracking service."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.context import get_request_id
from src.llm.base import LLMUsage
from src.models.usage import UsageLog
from src.repositories.usage_repository import UsageRepository


class UsageService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.usage = UsageRepository(session)

    async def record(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID | None,
        agent_id: uuid.UUID | None,
        provider: str,
        model: str,
        usage: LLMUsage,
        latency_ms: int,
        request_id: str | None = None,
    ) -> UsageLog:
        return await self.usage.create(
            user_id=user_id,
            conversation_id=conversation_id,
            agent_id=agent_id,
            provider=provider,
            model=model,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
            latency_ms=latency_ms,
            request_id=request_id or get_request_id(),
        )

    async def summary(
        self, *, user_id: uuid.UUID, since: datetime | None = None
    ) -> dict:
        return await self.usage.summary(user_id=user_id, since=since)

"""Long-term user memory service."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.exceptions import NotFoundError
from src.models.memory import Memory
from src.repositories.memory_repository import MemoryRepository
from src.schemas.memory import MemoryCreate, MemoryUpdate


class MemoryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.memories = MemoryRepository(session)

    async def create(self, user_id: uuid.UUID, payload: MemoryCreate) -> Memory:
        memory = await self.memories.create(
            user_id=user_id,
            content=payload.content,
            key=payload.key,
            importance=payload.importance,
        )
        await self.session.commit()
        return memory

    async def get(self, user_id: uuid.UUID, memory_id: uuid.UUID) -> Memory:
        memory = await self.memories.get_for_user(memory_id, user_id)
        if memory is None:
            raise NotFoundError("Memory not found")
        return memory

    async def list(
        self, user_id: uuid.UUID, *, offset: int, limit: int
    ) -> list[Memory]:
        return await self.memories.list_for_user(
            user_id=user_id, offset=offset, limit=limit
        )

    async def count(self, user_id: uuid.UUID) -> int:
        return await self.memories.count_for_user(user_id)

    async def update(
        self, user_id: uuid.UUID, memory_id: uuid.UUID, payload: MemoryUpdate
    ) -> Memory:
        memory = await self.get(user_id, memory_id)
        for field in payload.model_fields_set:
            value = getattr(payload, field)
            setattr(memory, field, value)
        await self.session.commit()
        await self.session.refresh(memory)
        return memory

    async def delete(self, user_id: uuid.UUID, memory_id: uuid.UUID) -> None:
        memory = await self.get(user_id, memory_id)
        await self.memories.delete(memory)
        await self.session.commit()

    async def prompt_memories(self, user_id: uuid.UUID, *, limit: int = 10) -> list[str]:
        memories = await self.memories.top_for_prompt(user_id, limit=limit)
        return [memory.content for memory in memories]

"""Long-term memory persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select

from src.models.memory import Memory
from src.repositories.base import BaseRepository


class MemoryRepository(BaseRepository[Memory]):
    model = Memory

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        content: str,
        key: str | None = None,
        importance: int = 3,
    ) -> Memory:
        memory = Memory(
            user_id=user_id, content=content, key=key, importance=importance
        )
        return await self.add(memory)

    async def get_for_user(
        self, memory_id: uuid.UUID, user_id: uuid.UUID
    ) -> Memory | None:
        result = await self.session.execute(
            select(Memory).where(Memory.id == memory_id, Memory.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self, *, user_id: uuid.UUID, offset: int, limit: int
    ) -> list[Memory]:
        result = await self.session.execute(
            select(Memory)
            .where(Memory.user_id == user_id)
            .order_by(Memory.importance.desc(), Memory.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_for_user(self, user_id: uuid.UUID) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(Memory)
                .where(Memory.user_id == user_id)
            )
            or 0
        )

    async def top_for_prompt(
        self, user_id: uuid.UUID, *, limit: int = 10
    ) -> list[Memory]:
        result = await self.session.execute(
            select(Memory)
            .where(Memory.user_id == user_id)
            .order_by(Memory.importance.desc(), Memory.updated_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

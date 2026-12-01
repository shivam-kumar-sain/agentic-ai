"""User persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select

from src.models.user import User
from src.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(
            select(User).where(func.lower(User.email) == email.lower())
        )
        return result.scalar_one_or_none()

    async def list_paginated(self, *, offset: int, limit: int) -> list[User]:
        result = await self.session.execute(
            select(User).order_by(User.created_at.desc()).offset(offset).limit(limit)
        )
        return list(result.scalars().all())

    async def count(self) -> int:
        return int(await self.session.scalar(select(func.count()).select_from(User)) or 0)

    async def create(
        self,
        *,
        email: str,
        hashed_password: str,
        full_name: str = "",
        role: str = "user",
    ) -> User:
        user = User(
            email=email.lower(),
            hashed_password=hashed_password,
            full_name=full_name,
            role=role,
        )
        return await self.add(user)

    async def delete_by_id(self, user_id: uuid.UUID) -> bool:
        user = await self.get(user_id)
        if user is None:
            return False
        await self.delete(user)
        return True

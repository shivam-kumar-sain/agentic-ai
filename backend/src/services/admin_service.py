"""Administrative operations."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from src.core.exceptions import AppValidationError, NotFoundError
from src.models.user import User
from src.repositories.usage_repository import AuditLogRepository
from src.repositories.user_repository import UserRepository


class AdminService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.audit = AuditLogRepository(session)

    async def list_users(self, *, offset: int, limit: int) -> list[User]:
        return await self.users.list_paginated(offset=offset, limit=limit)

    async def count_users(self) -> int:
        return await self.users.count()

    async def set_user_active(
        self, *, actor: User, user_id: uuid.UUID, is_active: bool
    ) -> User:
        if actor.id == user_id and not is_active:
            raise AppValidationError("You cannot disable your own account")
        target = await self.users.get(user_id)
        if target is None:
            raise NotFoundError("User not found")
        target.is_active = is_active
        if not is_active:
            target.token_version += 1
        await self.audit.create(
            user_id=actor.id,
            action="admin.user_activated" if is_active else "admin.user_disabled",
            resource_type="user",
            resource_id=str(target.id),
        )
        await self.session.commit()
        await self.session.refresh(target)
        return target

    async def list_audit_logs(self, *, offset: int, limit: int):
        return await self.audit.list_all(offset=offset, limit=limit)

    async def count_audit_logs(self) -> int:
        return await self.audit.count_all()


__all__ = ["AdminService"]

"""Usage and audit log persistence."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import func, select

from src.models.usage import AuditLog, UsageLog
from src.repositories.base import BaseRepository


class UsageRepository(BaseRepository[UsageLog]):
    model = UsageLog

    async def create(self, **values: Any) -> UsageLog:
        log = UsageLog(**values)
        return await self.add(log)

    async def summary(
        self, *, user_id: uuid.UUID, since: datetime | None = None
    ) -> dict[str, Any]:
        filters = [UsageLog.user_id == user_id]
        if since is not None:
            filters.append(UsageLog.created_at >= since)

        totals = await self.session.execute(
            select(
                func.count(UsageLog.id),
                func.coalesce(func.sum(UsageLog.prompt_tokens), 0),
                func.coalesce(func.sum(UsageLog.completion_tokens), 0),
                func.coalesce(func.sum(UsageLog.total_tokens), 0),
                func.coalesce(func.avg(UsageLog.latency_ms), 0),
            ).where(*filters)
        )
        requests, prompt, completion, total, avg_latency = totals.one()

        by_model_rows = await self.session.execute(
            select(
                UsageLog.model,
                func.count(UsageLog.id),
                func.coalesce(func.sum(UsageLog.total_tokens), 0),
            )
            .where(*filters)
            .group_by(UsageLog.model)
            .order_by(func.sum(UsageLog.total_tokens).desc())
        )
        by_model = [
            {"model": model, "requests": count, "total_tokens": tokens}
            for model, count, tokens in by_model_rows.all()
        ]
        return {
            "requests": int(requests or 0),
            "prompt_tokens": int(prompt or 0),
            "completion_tokens": int(completion or 0),
            "total_tokens": int(total or 0),
            "avg_latency_ms": float(avg_latency or 0),
            "by_model": by_model,
        }


class AuditLogRepository(BaseRepository[AuditLog]):
    model = AuditLog

    async def create(self, **values: Any) -> AuditLog:
        log = AuditLog(**values)
        return await self.add(log)

    async def list_for_user(
        self, *, user_id: uuid.UUID, offset: int, limit: int
    ) -> list[AuditLog]:
        result = await self.session.execute(
            select(AuditLog)
            .where(AuditLog.user_id == user_id)
            .order_by(AuditLog.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_all(self, *, offset: int, limit: int) -> list[AuditLog]:
        result = await self.session.execute(
            select(AuditLog)
            .order_by(AuditLog.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_all(self) -> int:
        result = await self.session.execute(select(func.count(AuditLog.id)))
        return int(result.scalar_one())

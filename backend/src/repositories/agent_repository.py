"""Agent, execution and tool persistence."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, or_, select

from src.models.agent import Agent, AgentExecution, Tool
from src.repositories.base import BaseRepository


class AgentRepository(BaseRepository[Agent]):
    model = Agent

    async def create(self, **values) -> Agent:  # type: ignore[no-untyped-def]
        agent = Agent(**values)
        return await self.add(agent)

    async def get_accessible(
        self, agent_id: uuid.UUID, user_id: uuid.UUID
    ) -> Agent | None:
        result = await self.session.execute(
            select(Agent).where(
                Agent.id == agent_id,
                Agent.is_active.is_(True),
                or_(Agent.owner_id == user_id, Agent.is_public.is_(True)),
            )
        )
        return result.scalar_one_or_none()

    async def list_accessible(
        self, *, user_id: uuid.UUID, offset: int, limit: int
    ) -> list[Agent]:
        result = await self.session.execute(
            select(Agent)
            .where(
                Agent.is_active.is_(True),
                or_(Agent.owner_id == user_id, Agent.is_public.is_(True)),
            )
            .order_by(Agent.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_accessible(self, user_id: uuid.UUID) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(Agent)
                .where(
                    Agent.is_active.is_(True),
                    or_(Agent.owner_id == user_id, Agent.is_public.is_(True)),
                )
            )
            or 0
        )

    async def get_default(self, name: str) -> Agent | None:
        result = await self.session.execute(
            select(Agent).where(
                Agent.owner_id.is_(None),
                Agent.is_public.is_(True),
                Agent.name == name,
            )
        )
        return result.scalar_one_or_none()


class AgentExecutionRepository(BaseRepository[AgentExecution]):
    model = AgentExecution

    async def create(self, **values: Any) -> AgentExecution:
        execution = AgentExecution(**values)
        return await self.add(execution)

    async def finish(
        self,
        execution: AgentExecution,
        *,
        status: str,
        output: str | None,
        steps: list[dict[str, Any]],
        prompt_tokens: int,
        completion_tokens: int,
        duration_ms: int,
        error: str | None = None,
    ) -> None:
        execution.status = status
        execution.output = output
        execution.steps = steps
        execution.prompt_tokens = prompt_tokens
        execution.completion_tokens = completion_tokens
        execution.duration_ms = duration_ms
        execution.error = error
        await self.session.flush()

    async def list_for_user(
        self, *, user_id: uuid.UUID, offset: int, limit: int
    ) -> list[AgentExecution]:
        result = await self.session.execute(
            select(AgentExecution)
            .where(AgentExecution.user_id == user_id)
            .order_by(AgentExecution.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_for_user(self, user_id: uuid.UUID) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(AgentExecution)
                .where(AgentExecution.user_id == user_id)
            )
            or 0
        )


class ToolRepository(BaseRepository[Tool]):
    model = Tool

    async def upsert(
        self,
        *,
        name: str,
        description: str,
        parameters: dict[str, Any],
        is_builtin: bool = True,
    ) -> Tool:
        result = await self.session.execute(select(Tool).where(Tool.name == name))
        tool = result.scalar_one_or_none()
        if tool is None:
            tool = Tool(
                name=name,
                description=description,
                parameters=parameters,
                is_builtin=is_builtin,
            )
            return await self.add(tool)
        tool.description = description
        tool.parameters = parameters
        await self.session.flush()
        return tool

    async def list_all(self) -> list[Tool]:
        result = await self.session.execute(select(Tool).order_by(Tool.name.asc()))
        return list(result.scalars().all())

    async def get_by_name(self, name: str) -> Tool | None:
        result = await self.session.execute(select(Tool).where(Tool.name == name))
        return result.scalar_one_or_none()

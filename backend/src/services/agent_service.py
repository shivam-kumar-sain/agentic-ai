"""Agent CRUD and execution service."""

from __future__ import annotations

import uuid
from time import perf_counter

from sqlalchemy.ext.asyncio import AsyncSession
from src.agents.orchestrator import AgentOrchestrator, AgentRunResult
from src.core.config import Settings
from src.core.exceptions import (
    AgentExecutionError,
    AppValidationError,
    AuthorizationError,
    NotFoundError,
)
from src.core.logging import get_logger
from src.llm.base import ChatMessage, LLMUsage
from src.models.agent import Agent
from src.prompts.system import build_system_prompt
from src.repositories.agent_repository import (
    AgentExecutionRepository,
    AgentRepository,
    ToolRepository,
)
from src.repositories.conversation_repository import (
    ConversationRepository,
    MessageRepository,
)
from src.repositories.memory_repository import MemoryRepository
from src.schemas.agent import AgentCreate, AgentRunRequest, AgentRunResponse, AgentStep, AgentUpdate
from src.services.memory_service import MemoryService
from src.services.usage_service import UsageService
from src.tools.base import ToolContext, ToolRegistry

logger = get_logger(__name__)


class AgentService:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        registry: ToolRegistry,
        orchestrator: AgentOrchestrator,
    ) -> None:
        self.session = session
        self.settings = settings
        self.registry = registry
        self.orchestrator = orchestrator
        self.agents = AgentRepository(session)
        self.executions = AgentExecutionRepository(session)
        self.tools = ToolRepository(session)
        self.conversations = ConversationRepository(session)
        self.messages = MessageRepository(session)
        self.memories = MemoryRepository(session)
        self.memory_service = MemoryService(session)
        self.usage = UsageService(session)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def _validate_tools(self, tools: list[str]) -> list[str]:
        known = set(self.registry.names())
        unknown = [name for name in tools if name not in known]
        if unknown:
            raise AppValidationError(
                f"Unknown tool(s): {', '.join(sorted(unknown))}"
            )
        deduplicated: list[str] = []
        for name in tools:
            if name not in deduplicated:
                deduplicated.append(name)
        return deduplicated

    async def create(self, user_id: uuid.UUID, payload: AgentCreate) -> Agent:
        tools = self._validate_tools(payload.tools)
        agent = await self.agents.create(
            owner_id=user_id,
            name=payload.name,
            description=payload.description,
            system_prompt=payload.system_prompt,
            model=payload.model,
            tools=tools,
            is_public=payload.is_public,
        )
        await self.session.commit()
        return agent

    async def list(
        self, user_id: uuid.UUID, *, offset: int, limit: int
    ) -> list[Agent]:
        return await self.agents.list_accessible(
            user_id=user_id, offset=offset, limit=limit
        )

    async def count(self, user_id: uuid.UUID) -> int:
        return await self.agents.count_accessible(user_id)

    async def get(self, user_id: uuid.UUID, agent_id: uuid.UUID) -> Agent:
        agent = await self.agents.get_accessible(agent_id, user_id)
        if agent is None:
            raise NotFoundError("Agent not found")
        return agent

    async def update(
        self, user_id: uuid.UUID, agent_id: uuid.UUID, payload: AgentUpdate
    ) -> Agent:
        agent = await self.get(user_id, agent_id)
        if agent.owner_id != user_id:
            raise AuthorizationError("Only the agent owner can modify this agent")
        fields = payload.model_fields_set
        if "tools" in fields and payload.tools is not None:
            agent.tools = self._validate_tools(payload.tools)
        for field in fields - {"tools"}:
            setattr(agent, field, getattr(payload, field))
        await self.session.commit()
        await self.session.refresh(agent)
        return agent

    async def delete(self, user_id: uuid.UUID, agent_id: uuid.UUID) -> None:
        agent = await self.get(user_id, agent_id)
        if agent.owner_id != user_id:
            raise AuthorizationError("Only the agent owner can delete this agent")
        await self.agents.delete(agent)
        await self.session.commit()

    async def list_tools(self):  # type: ignore[no-untyped-def]
        return await self.tools.list_all()

    async def list_executions(
        self, user_id: uuid.UUID, *, offset: int, limit: int
    ):  # type: ignore[no-untyped-def]
        return await self.executions.list_for_user(
            user_id=user_id, offset=offset, limit=limit
        )

    async def count_executions(self, user_id: uuid.UUID) -> int:
        return await self.executions.count_for_user(user_id)

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    async def run(
        self, user_id: uuid.UUID, agent_id: uuid.UUID, payload: AgentRunRequest
    ) -> AgentRunResponse:
        agent = await self.get(user_id, agent_id)
        history: list[ChatMessage] = []
        knowledge_base_id: uuid.UUID | None = None
        if payload.conversation_id:
            conversation = await self.conversations.get_for_user(
                payload.conversation_id, user_id
            )
            if conversation is None:
                raise NotFoundError("Conversation not found")
            knowledge_base_id = conversation.knowledge_base_id
            recent = await self.messages.recent_for_prompt(
                conversation.id, limit=self.settings.max_history_messages
            )
            history = [
                ChatMessage(role=message.role, content=message.content)
                for message in recent
            ]

        result = await self.execute(
            user_id=user_id,
            agent=agent,
            user_input=payload.input,
            history=history,
            conversation_id=payload.conversation_id,
            knowledge_base_id=knowledge_base_id,
        )
        await self.session.commit()
        return AgentRunResponse(
            output=result.output,
            steps=[AgentStep(**step) for step in result.steps],
            model=result.model,
            usage={
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "total_tokens": result.prompt_tokens + result.completion_tokens,
            },
            duration_ms=result.duration_ms,
        )

    async def execute(
        self,
        *,
        user_id: uuid.UUID,
        agent: Agent,
        user_input: str,
        history: list[ChatMessage],
        conversation_id: uuid.UUID | None = None,
        knowledge_base_id: uuid.UUID | None = None,
        request_id: str | None = None,
        system_prompt_prefix: str | None = None,
    ) -> AgentRunResult:
        started = perf_counter()
        memories = await self.memory_service.prompt_memories(user_id)
        base_prompt = agent.system_prompt
        if system_prompt_prefix:
            base_prompt = f"{system_prompt_prefix}\n\n{base_prompt}"
        system_prompt = build_system_prompt(base_prompt=base_prompt, memories=memories)

        execution = await self.executions.create(
            agent_id=agent.id,
            user_id=user_id,
            conversation_id=conversation_id,
            status="running",
            input=user_input,
            steps=[],
            error=None,
        )

        context = ToolContext(
            user_id=user_id,
            conversation_id=conversation_id,
            knowledge_base_id=knowledge_base_id,
            request_id=request_id,
            memory_repository=self.memories,
            collected_citations=[],
        )
        try:
            result = await self.orchestrator.run(
                system_prompt=system_prompt,
                history=history,
                user_input=user_input,
                tool_names=list(agent.tools or []),
                model=agent.model,
                context=context,
            )
        except Exception as exc:
            duration_ms = int((perf_counter() - started) * 1000)
            await self.executions.finish(
                execution,
                status="failed",
                output=None,
                steps=[],
                prompt_tokens=0,
                completion_tokens=0,
                duration_ms=duration_ms,
                error=str(exc)[:2000],
            )
            await self.session.commit()
            if isinstance(exc, AgentExecutionError):
                raise
            logger.exception("Agent execution failed")
            raise AgentExecutionError() from exc

        await self.executions.finish(
            execution,
            status="completed",
            output=result.output,
            steps=result.steps,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            duration_ms=result.duration_ms,
        )
        usage = LLMUsage(
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
        )
        if usage.total_tokens:
            await self.usage.record(
                user_id=user_id,
                conversation_id=conversation_id,
                agent_id=agent.id,
                provider=self.orchestrator.llm_provider_name,
                model=result.model,
                usage=usage,
                latency_ms=result.duration_ms,
                request_id=request_id,
            )
        return result

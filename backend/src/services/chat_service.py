"""Chat orchestration: conversations, messages, RAG and streaming."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from src.agents.orchestrator import AgentOrchestrator
from src.core.config import Settings
from src.core.exceptions import (
    AgentExecutionError,
    AppError,
    LLMProviderError,
    NotFoundError,
)
from src.core.logging import get_logger
from src.llm.base import BaseLLMProvider, ChatMessage, LLMUsage, estimate_tokens
from src.models.agent import Agent
from src.models.conversation import Conversation, Message
from src.prompts.system import build_rag_context, build_system_prompt
from src.repositories.agent_repository import AgentRepository
from src.repositories.conversation_repository import (
    ConversationRepository,
    MessageRepository,
)
from src.repositories.document_repository import KnowledgeBaseRepository
from src.retrieval.retriever import RetrievedChunk, Retriever
from src.schemas.chat import (
    ChatResponse,
    Citation,
    ConversationCreate,
    ConversationPublic,
    ConversationUpdate,
    MessageCreate,
    MessagePublic,
    TokenUsage,
)
from src.services.agent_service import AgentService
from src.services.memory_service import MemoryService
from src.services.usage_service import UsageService
from src.tools.base import ToolRegistry
from starlette.requests import Request

logger = get_logger(__name__)

SessionFactory = async_sessionmaker[AsyncSession]


@dataclass
class StreamEvent:
    event: str
    data: dict[str, Any]


@dataclass
class StreamContext:
    user_id: uuid.UUID
    conversation_id: uuid.UUID
    conversation_title: str
    agent_id: uuid.UUID | None
    knowledge_base_id: uuid.UUID | None
    model: str | None
    history: list[ChatMessage]
    user_content: str
    user_message_id: uuid.UUID
    assistant_message_id: uuid.UUID
    citations: list[dict[str, Any]] = field(default_factory=list)
    memories: list[str] = field(default_factory=list)
    rag_context: str = ""


class ChatService:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        llm: BaseLLMProvider,
        orchestrator: AgentOrchestrator,
        registry: ToolRegistry,
        retriever: Retriever,
        session_factory: SessionFactory,
    ) -> None:
        self.session = session
        self.settings = settings
        self.llm = llm
        self.orchestrator = orchestrator
        self.registry = registry
        self.retriever = retriever
        self.session_factory = session_factory
        self.conversations = ConversationRepository(session)
        self.messages = MessageRepository(session)
        self.agents = AgentRepository(session)
        self.knowledge_bases = KnowledgeBaseRepository(session)
        self.memory_service = MemoryService(session)
        self.usage = UsageService(session)
        self.agent_service = AgentService(session, settings, registry, orchestrator)

    # ------------------------------------------------------------------
    # Conversation management
    # ------------------------------------------------------------------
    async def create_conversation(
        self, user_id: uuid.UUID, payload: ConversationCreate
    ) -> Conversation:
        if payload.agent_id is not None:
            agent = await self.agents.get_accessible(payload.agent_id, user_id)
            if agent is None:
                raise NotFoundError("Agent not found")
        if payload.knowledge_base_id is not None:
            knowledge_base = await self.knowledge_bases.get_for_user(
                payload.knowledge_base_id, user_id
            )
            if knowledge_base is None:
                raise NotFoundError("Knowledge base not found")
        title = (payload.title or "New chat").strip() or "New chat"
        conversation = await self.conversations.create(
            user_id=user_id,
            title=title,
            agent_id=payload.agent_id,
            knowledge_base_id=payload.knowledge_base_id,
            model=payload.model,
        )
        await self.session.commit()
        return conversation

    async def list_conversations(
        self,
        user_id: uuid.UUID,
        *,
        offset: int,
        limit: int,
        include_archived: bool = False,
    ) -> list[Conversation]:
        return await self.conversations.list_for_user(
            user_id=user_id,
            offset=offset,
            limit=limit,
            include_archived=include_archived,
        )

    async def count_conversations(
        self, user_id: uuid.UUID, *, include_archived: bool = False
    ) -> int:
        return await self.conversations.count_for_user(
            user_id, include_archived=include_archived
        )

    async def get_conversation(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> Conversation:
        conversation = await self.conversations.get_for_user(conversation_id, user_id)
        if conversation is None:
            raise NotFoundError("Conversation not found")
        return conversation

    async def update_conversation(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        payload: ConversationUpdate,
    ) -> Conversation:
        conversation = await self.get_conversation(user_id, conversation_id)
        fields = payload.model_fields_set
        if "agent_id" in fields and payload.agent_id is not None:
            agent = await self.agents.get_accessible(payload.agent_id, user_id)
            if agent is None:
                raise NotFoundError("Agent not found")
        if "knowledge_base_id" in fields and payload.knowledge_base_id is not None:
            knowledge_base = await self.knowledge_bases.get_for_user(
                payload.knowledge_base_id, user_id
            )
            if knowledge_base is None:
                raise NotFoundError("Knowledge base not found")
        for field_name in fields:
            value = getattr(payload, field_name)
            if field_name == "title" and value is not None:
                value = value.strip() or conversation.title
            setattr(conversation, field_name, value)
        await self.conversations.touch(conversation)
        await self.session.commit()
        return conversation

    async def delete_conversation(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> None:
        conversation = await self.get_conversation(user_id, conversation_id)
        await self.conversations.delete(conversation)
        await self.session.commit()

    async def list_messages(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        *,
        offset: int,
        limit: int,
    ) -> list[Message]:
        await self.get_conversation(user_id, conversation_id)
        return await self.messages.list_for_conversation(
            conversation_id, offset=offset, limit=limit
        )

    async def count_messages(
        self, user_id: uuid.UUID, conversation_id: uuid.UUID
    ) -> int:
        await self.get_conversation(user_id, conversation_id)
        return await self.messages.count_for_conversation(conversation_id)

    # ------------------------------------------------------------------
    # Sending messages (non-streaming)
    # ------------------------------------------------------------------
    async def send_message(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        payload: MessageCreate,
    ) -> ChatResponse:
        conversation = await self.get_conversation(user_id, conversation_id)
        agent = await self._resolve_agent(user_id, conversation)
        history = await self._history(conversation.id)
        citations, rag_context = await self._retrieve_context(
            user_id, conversation, payload.content, payload.use_rag
        )
        memories = await self.memory_service.prompt_memories(user_id)

        self._maybe_set_title(conversation, payload.content)
        user_message = await self.messages.create(
            conversation_id=conversation.id,
            role="user",
            content=payload.content,
            status="completed",
        )
        await self.conversations.touch(conversation)
        await self.session.commit()

        started = perf_counter()
        usage = LLMUsage()
        model = conversation.model or self.llm.default_model
        tool_steps: list[dict[str, Any]] = []
        try:
            if agent is not None:
                result = await self.agent_service.execute(
                    user_id=user_id,
                    agent=agent,
                    user_input=payload.content,
                    history=history,
                    conversation_id=conversation.id,
                    knowledge_base_id=conversation.knowledge_base_id,
                )
                content = result.output
                model = result.model
                usage = LLMUsage(
                    prompt_tokens=result.prompt_tokens,
                    completion_tokens=result.completion_tokens,
                )
                citations = self._merge_citations(citations, result.citations)
                tool_steps = result.steps
                latency_ms = result.duration_ms
            else:
                response = await self.llm.chat(
                    self._build_messages(history, payload.content, memories, rag_context),
                    model=conversation.model,
                )
                content = response.content
                model = response.model
                usage = response.usage
                latency_ms = int((perf_counter() - started) * 1000)
        except AppError as exc:
            await self.session.rollback()
            await self._store_error_message(conversation.id, exc)
            raise
        except Exception as exc:
            await self.session.rollback()
            logger.exception("Chat generation failed")
            await self._store_error_message(
                conversation.id,
                AgentExecutionError("Chat generation failed"),
            )
            raise AgentExecutionError("Chat generation failed") from exc

        assistant_message = await self.messages.create(
            conversation_id=conversation.id,
            role="assistant",
            content=content,
            status="completed",
            citations=citations or None,
            tool_calls=tool_steps or None,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            latency_ms=latency_ms,
        )
        if agent is None and usage.total_tokens:
            await self.usage.record(
                user_id=user_id,
                conversation_id=conversation.id,
                agent_id=None,
                provider=self.llm.provider_name,
                model=model,
                usage=usage,
                latency_ms=latency_ms,
            )
        await self.conversations.touch(conversation)
        await self.session.commit()

        return ChatResponse(
            conversation=ConversationPublic.model_validate(conversation),
            user_message=MessagePublic.model_validate(user_message),
            assistant_message=MessagePublic.model_validate(assistant_message),
            citations=[Citation(**citation) for citation in citations],
            usage=TokenUsage(
                provider=self.llm.provider_name,
                model=model,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
                total_tokens=usage.total_tokens,
                latency_ms=latency_ms,
            ),
        )

    # ------------------------------------------------------------------
    # Streaming
    # ------------------------------------------------------------------
    async def prepare_stream(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        payload: MessageCreate,
    ) -> StreamContext:
        conversation = await self.get_conversation(user_id, conversation_id)
        await self._resolve_agent(user_id, conversation)
        history = await self._history(conversation.id)
        citations, rag_context = await self._retrieve_context(
            user_id, conversation, payload.content, payload.use_rag
        )
        memories = await self.memory_service.prompt_memories(user_id)

        self._maybe_set_title(conversation, payload.content)
        user_message = await self.messages.create(
            conversation_id=conversation.id,
            role="user",
            content=payload.content,
            status="completed",
        )
        assistant_message = await self.messages.create(
            conversation_id=conversation.id,
            role="assistant",
            content="",
            status="streaming",
        )
        await self.conversations.touch(conversation)
        await self.session.commit()

        return StreamContext(
            user_id=user_id,
            conversation_id=conversation.id,
            conversation_title=conversation.title,
            agent_id=conversation.agent_id,
            knowledge_base_id=conversation.knowledge_base_id,
            model=conversation.model,
            history=history,
            user_content=payload.content,
            user_message_id=user_message.id,
            assistant_message_id=assistant_message.id,
            citations=citations,
            memories=memories,
            rag_context=rag_context,
        )

    async def stream_events(
        self, context: StreamContext, request: Request
    ) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(
            event="meta",
            data={
                "conversation_id": str(context.conversation_id),
                "user_message_id": str(context.user_message_id),
                "message_id": str(context.assistant_message_id),
            },
        )

        started = perf_counter()
        content = ""
        usage = LLMUsage()
        model = context.model or self.llm.default_model
        citations = list(context.citations)
        tool_steps: list[dict[str, Any]] = []
        status = "completed"
        usage_recorded = False
        latency_ms = 0

        try:
            if context.agent_id is not None:
                async with self.session_factory() as session:
                    agents = AgentRepository(session)
                    agent = await agents.get_accessible(
                        context.agent_id, context.user_id
                    )
                    if agent is None:
                        raise NotFoundError("Agent not found")
                    service = AgentService(
                        session, self.settings, self.registry, self.orchestrator
                    )
                    result = await service.execute(
                        user_id=context.user_id,
                        agent=agent,
                        user_input=context.user_content,
                        history=context.history,
                        conversation_id=context.conversation_id,
                        knowledge_base_id=context.knowledge_base_id,
                    )
                    await session.commit()
                content = result.output
                model = result.model
                usage = LLMUsage(
                    prompt_tokens=result.prompt_tokens,
                    completion_tokens=result.completion_tokens,
                )
                citations = self._merge_citations(citations, result.citations)
                tool_steps = result.steps
                latency_ms = result.duration_ms
                usage_recorded = True

                for piece in self._chunk_text(content):
                    if await request.is_disconnected():
                        status = "stopped"
                        break
                    yield StreamEvent(event="token", data={"delta": piece})
            else:
                messages = self._build_messages(
                    context.history,
                    context.user_content,
                    context.memories,
                    context.rag_context,
                )
                async for chunk in self.llm.stream(
                    messages, model=context.model
                ):
                    if chunk.usage is not None:
                        usage = chunk.usage
                    if chunk.delta:
                        content += chunk.delta
                        yield StreamEvent(event="token", data={"delta": chunk.delta})
                    if await request.is_disconnected():
                        status = "stopped"
                        break
                latency_ms = int((perf_counter() - started) * 1000)
                if usage.total_tokens == 0:
                    prompt_text = "\n".join(message.content for message in messages)
                    usage = LLMUsage(
                        prompt_tokens=estimate_tokens(prompt_text),
                        completion_tokens=estimate_tokens(content),
                    )
        except AppError as exc:
            logger.warning("Streaming generation failed: %s", exc.code)
            status = "error"
            await self._finish_stream(
                context,
                content=content,
                status=status,
                citations=citations,
                usage=usage,
                model=model,
                latency_ms=int((perf_counter() - started) * 1000),
                tool_steps=tool_steps,
                record_usage=not usage_recorded,
            )
            yield StreamEvent(
                event="error", data={"message": exc.message, "code": exc.code}
            )
            return
        except Exception:
            logger.exception("Streaming generation failed")
            status = "error"
            await self._finish_stream(
                context,
                content=content,
                status=status,
                citations=citations,
                usage=usage,
                model=model,
                latency_ms=int((perf_counter() - started) * 1000),
                tool_steps=tool_steps,
                record_usage=not usage_recorded,
            )
            yield StreamEvent(
                event="error",
                data={"message": "The assistant could not complete this response"},
            )
            return

        if latency_ms == 0:
            latency_ms = int((perf_counter() - started) * 1000)
        await self._finish_stream(
            context,
            content=content,
            status=status,
            citations=citations,
            usage=usage,
            model=model,
            latency_ms=latency_ms,
            tool_steps=tool_steps,
            record_usage=not usage_recorded,
        )
        yield StreamEvent(
            event="done",
            data={
                "message_id": str(context.assistant_message_id),
                "conversation_id": str(context.conversation_id),
                "status": status,
                "citations": citations,
                "usage": {
                    "provider": self.llm.provider_name,
                    "model": model,
                    "prompt_tokens": usage.prompt_tokens,
                    "completion_tokens": usage.completion_tokens,
                    "total_tokens": usage.total_tokens,
                    "latency_ms": latency_ms,
                },
            },
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    async def _resolve_agent(
        self, user_id: uuid.UUID, conversation: Conversation
    ) -> Agent | None:
        if conversation.agent_id is None:
            return None
        agent = await self.agents.get_accessible(conversation.agent_id, user_id)
        if agent is None:
            raise NotFoundError("The conversation's agent is no longer available")
        return agent

    async def _history(self, conversation_id: uuid.UUID) -> list[ChatMessage]:
        recent = await self.messages.recent_for_prompt(
            conversation_id, limit=self.settings.max_history_messages
        )
        return [
            ChatMessage(role=message.role, content=message.content)
            for message in recent
        ]

    async def _retrieve_context(
        self,
        user_id: uuid.UUID,
        conversation: Conversation,
        query: str,
        use_rag: bool | None,
    ) -> tuple[list[dict[str, Any]], str]:
        if conversation.knowledge_base_id is None or use_rag is False:
            return [], ""
        try:
            chunks: list[RetrievedChunk] = await self.retriever.retrieve(
                query,
                user_id=user_id,
                knowledge_base_id=conversation.knowledge_base_id,
            )
        except Exception as exc:
            logger.warning("RAG retrieval failed; continuing without context: %s", exc)
            return [], ""
        citations = [chunk.to_citation() for chunk in chunks]
        return citations, build_rag_context(chunks)

    def _build_messages(
        self,
        history: list[ChatMessage],
        user_content: str,
        memories: list[str],
        rag_context: str,
    ) -> list[ChatMessage]:
        system_prompt = build_system_prompt(
            memories=memories, context=rag_context or None
        )
        return [
            ChatMessage(role="system", content=system_prompt),
            *history,
            ChatMessage(role="user", content=user_content),
        ]

    @staticmethod
    def _maybe_set_title(conversation: Conversation, content: str) -> None:
        if conversation.title == "New chat":
            title = content.strip().splitlines()[0][:60].strip()
            if title:
                conversation.title = title

    @staticmethod
    def _merge_citations(
        primary: list[dict[str, Any]], secondary: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        merged: list[dict[str, Any]] = []
        seen: set[tuple[str, int]] = set()
        for citation in [*primary, *secondary]:
            key = (str(citation.get("document_id")), int(citation.get("chunk_index", 0)))
            if key in seen:
                continue
            seen.add(key)
            merged.append(citation)
        return merged

    @staticmethod
    def _chunk_text(text: str, size: int = 32) -> list[str]:
        if not text:
            return []
        return [text[index : index + size] for index in range(0, len(text), size)]

    async def _store_error_message(
        self, conversation_id: uuid.UUID, error: AppError
    ) -> None:
        try:
            if error.code == "llm_provider_error":
                message = "The language model provider is currently unavailable."
            else:
                message = "The assistant could not complete this response."
            await self.messages.create(
                conversation_id=conversation_id,
                role="assistant",
                content=message,
                status="error",
            )
            await self.session.commit()
        except Exception:  # pragma: no cover - best effort
            await self.session.rollback()
            logger.exception("Failed to persist error message")

    async def _finish_stream(
        self,
        context: StreamContext,
        *,
        content: str,
        status: str,
        citations: list[dict[str, Any]],
        usage: LLMUsage,
        model: str,
        latency_ms: int,
        tool_steps: list[dict[str, Any]],
        record_usage: bool,
    ) -> None:
        try:
            async with self.session_factory() as session:
                messages = MessageRepository(session)
                await messages.finish(
                    context.assistant_message_id,
                    content=content,
                    status=status,
                    citations=citations or None,
                    tool_calls=tool_steps or None,
                    prompt_tokens=usage.prompt_tokens,
                    completion_tokens=usage.completion_tokens,
                    latency_ms=latency_ms,
                )
                conversations = ConversationRepository(session)
                conversation = await conversations.get(context.conversation_id)
                if conversation is not None:
                    await conversations.touch(conversation)
                if record_usage and usage.total_tokens:
                    await UsageService(session).record(
                        user_id=context.user_id,
                        conversation_id=context.conversation_id,
                        agent_id=context.agent_id,
                        provider=self.llm.provider_name,
                        model=model,
                        usage=usage,
                        latency_ms=latency_ms,
                    )
                await session.commit()
        except Exception:  # pragma: no cover - persistence best effort
            logger.exception("Failed to persist streamed message")


__all__ = ["ChatService", "LLMProviderError", "StreamContext", "StreamEvent"]

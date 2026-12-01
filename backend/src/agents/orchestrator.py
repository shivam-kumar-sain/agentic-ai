"""Multi-step tool-calling agent orchestration.

The orchestrator is independent of persistence and HTTP concerns. It receives
a system prompt, conversation history and a tool registry, then iteratively
lets the model plan, call tools and produce a final answer.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from src.core.config import Settings
from src.core.logging import get_logger
from src.llm.base import BaseLLMProvider, ChatMessage
from src.tools.base import ToolContext, ToolRegistry

logger = get_logger(__name__)


@dataclass
class AgentRunResult:
    output: str
    model: str
    steps: list[dict[str, Any]] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    duration_ms: int = 0


class AgentOrchestrator:
    def __init__(
        self,
        llm: BaseLLMProvider,
        registry: ToolRegistry,
        settings: Settings,
    ) -> None:
        self._llm = llm
        self._registry = registry
        self._max_steps = max(1, settings.agent_max_steps)

    @property
    def llm_provider_name(self) -> str:
        return self._llm.provider_name

    async def run(
        self,
        *,
        system_prompt: str,
        history: list[ChatMessage],
        user_input: str,
        tool_names: list[str],
        model: str | None,
        context: ToolContext,
    ) -> AgentRunResult:
        started = time.perf_counter()
        messages: list[ChatMessage] = [
            ChatMessage(role="system", content=system_prompt),
            *history,
            ChatMessage(role="user", content=user_input),
        ]
        tools = self._registry.definitions(tool_names) if tool_names else None
        steps: list[dict[str, Any]] = []
        prompt_tokens = 0
        completion_tokens = 0
        resolved_model = model or self._llm.default_model

        for step in range(1, self._max_steps + 1):
            response = await self._llm.chat(messages, model=model, tools=tools)
            resolved_model = response.model
            prompt_tokens += response.usage.prompt_tokens
            completion_tokens += response.usage.completion_tokens

            if not response.tool_calls:
                steps.append(
                    {"step": step, "type": "answer", "content": response.content}
                )
                duration_ms = int((time.perf_counter() - started) * 1000)
                logger.info(
                    "Agent finished in %s step(s) using tool calls (%sms)",
                    step,
                    duration_ms,
                )
                return AgentRunResult(
                    output=response.content,
                    model=resolved_model,
                    steps=steps,
                    citations=list(context.collected_citations),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    duration_ms=duration_ms,
                )

            messages.append(
                ChatMessage(
                    role="assistant",
                    content=response.content,
                    tool_calls=response.tool_calls,
                )
            )
            for call in response.tool_calls:
                steps.append(
                    {
                        "step": step,
                        "type": "tool_call",
                        "tool": call.name,
                        "arguments": call.arguments,
                    }
                )
                try:
                    observation = await self._registry.execute(
                        call.name, call.arguments, context
                    )
                except Exception as exc:
                    observation = f"Tool error: {exc}"
                    logger.warning("Tool call %s failed: %s", call.name, exc)
                steps.append(
                    {
                        "step": step,
                        "type": "tool_result",
                        "tool": call.name,
                        "result": observation,
                    }
                )
                messages.append(
                    ChatMessage(
                        role="tool",
                        content=observation,
                        tool_call_id=call.id,
                        name=call.name,
                    )
                )

        logger.warning("Agent reached the maximum of %s steps", self._max_steps)
        steps.append(
            {
                "step": self._max_steps,
                "type": "step_limit",
                "content": "Maximum tool steps reached",
            }
        )
        final_messages = [
            *messages,
            ChatMessage(
                role="user",
                content=(
                    "You have reached the tool-call limit. Provide your best final "
                    "answer now without calling any more tools."
                ),
            ),
        ]
        response = await self._llm.chat(final_messages, model=model, tools=None)
        prompt_tokens += response.usage.prompt_tokens
        completion_tokens += response.usage.completion_tokens
        duration_ms = int((time.perf_counter() - started) * 1000)
        steps.append(
            {"step": self._max_steps + 1, "type": "answer", "content": response.content}
        )
        return AgentRunResult(
            output=response.content,
            model=response.model,
            steps=steps,
            citations=list(context.collected_citations),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            duration_ms=duration_ms,
        )


__all__ = ["AgentOrchestrator", "AgentRunResult"]

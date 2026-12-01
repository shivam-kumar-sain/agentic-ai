"""Tool contracts and registry."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from jsonschema import ValidationError, validate

from src.core.exceptions import AgentExecutionError
from src.core.logging import get_logger

if TYPE_CHECKING:
    from src.repositories.memory_repository import MemoryRepository

logger = get_logger(__name__)


@dataclass
class ToolContext:
    """Execution context passed to every tool invocation."""

    user_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    knowledge_base_id: uuid.UUID | None = None
    request_id: str | None = None
    memory_repository: MemoryRepository | None = None
    collected_citations: list[dict[str, Any]] = field(default_factory=list)


class BaseTool(ABC):
    name: str
    description: str
    parameters: dict[str, Any]

    @abstractmethod
    async def execute(self, arguments: dict[str, Any], context: ToolContext) -> str:
        """Run the tool and return a textual observation."""

    def definition(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    """Holds available tools and validates/dispatches executions."""

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)

    def list_tools(self) -> list[BaseTool]:
        return [self._tools[name] for name in self.names()]

    def definitions(self, tool_names: list[str] | None = None) -> list[dict[str, Any]]:
        if tool_names is None:
            return [tool.definition() for tool in self.list_tools()]
        return [
            self._tools[name].definition()
            for name in tool_names
            if name in self._tools
        ]

    async def execute(
        self,
        name: str,
        arguments: dict[str, Any],
        context: ToolContext,
    ) -> str:
        tool = self.get(name)
        if tool is None:
            raise AgentExecutionError(f"Unknown tool: {name}")
        try:
            validate(instance=arguments, schema=tool.parameters)
        except ValidationError as exc:
            logger.warning("Tool argument validation failed for %s: %s", name, exc.message)
            raise AgentExecutionError(
                f"Invalid arguments for tool '{name}': {exc.message}"
            ) from exc
        try:
            return await tool.execute(arguments, context)
        except AgentExecutionError:
            raise
        except Exception as exc:
            logger.exception("Tool %s failed", name)
            raise AgentExecutionError(f"Tool '{name}' failed") from exc

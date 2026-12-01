"""Long-term memory tool."""

from __future__ import annotations

from typing import Any

from src.core.exceptions import AgentExecutionError
from src.tools.base import BaseTool, ToolContext


class RememberFactTool(BaseTool):
    name = "remember_fact"
    description = (
        "Persist a durable fact about the user that should be remembered in "
        "future conversations. Use only for genuinely useful long-term facts."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "content": {
                "type": "string",
                "description": "Concise fact to remember",
            },
            "key": {
                "type": "string",
                "description": "Optional short label for the fact",
            },
            "importance": {
                "type": "integer",
                "minimum": 1,
                "maximum": 5,
                "description": "Importance from 1 (low) to 5 (high)",
            },
        },
        "required": ["content"],
        "additionalProperties": False,
    }

    async def execute(self, arguments: dict[str, Any], context: ToolContext) -> str:
        if context.memory_repository is None:
            raise AgentExecutionError("Memory storage is not available")
        content = str(arguments["content"]).strip()
        if not content:
            raise AgentExecutionError("Memory content cannot be empty")
        await context.memory_repository.create(
            user_id=context.user_id,
            content=content,
            key=(arguments.get("key") or None),
            importance=int(arguments.get("importance") or 3),
        )
        return "Fact saved to long-term memory."

"""Registry factory wiring built-in tools."""

from __future__ import annotations

from src.retrieval.retriever import Retriever
from src.tools.base import ToolRegistry
from src.tools.calculator import CalculatorTool
from src.tools.datetime_tool import CurrentTimeTool
from src.tools.knowledge_search import KnowledgeSearchTool
from src.tools.memory_tool import RememberFactTool


def build_tool_registry(retriever: Retriever) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(CurrentTimeTool())
    registry.register(KnowledgeSearchTool(retriever))
    registry.register(RememberFactTool())
    return registry

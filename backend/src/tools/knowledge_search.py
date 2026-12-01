"""Knowledge base search tool."""

from __future__ import annotations

from typing import Any

from src.core.exceptions import AppValidationError
from src.retrieval.retriever import Retriever
from src.tools.base import BaseTool, ToolContext


class KnowledgeSearchTool(BaseTool):
    name = "knowledge_search"
    description = (
        "Search the user's private knowledge base(s) and return the most relevant "
        "document excerpts with source information."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Natural language search query",
            },
            "top_k": {
                "type": "integer",
                "minimum": 1,
                "maximum": 10,
                "description": "Number of excerpts to return (default 5)",
            },
        },
        "required": ["query"],
        "additionalProperties": False,
    }

    def __init__(self, retriever: Retriever) -> None:
        self._retriever = retriever

    async def execute(self, arguments: dict[str, Any], context: ToolContext) -> str:
        query = str(arguments["query"]).strip()
        if not query:
            raise AppValidationError("Search query cannot be empty")
        top_k = int(arguments.get("top_k") or 5)
        chunks = await self._retriever.retrieve(
            query,
            user_id=context.user_id,
            knowledge_base_id=context.knowledge_base_id,
            top_k=top_k,
        )
        if not chunks:
            return "No relevant documents were found in the knowledge base."
        lines: list[str] = []
        for index, chunk in enumerate(chunks, start=1):
            citation = chunk.to_citation()
            context.collected_citations.append(citation)
            lines.append(
                f"[{index}] {chunk.document_name} (chunk {chunk.chunk_index}, "
                f"score {chunk.score:.3f}):\n{chunk.text}"
            )
        return "\n\n".join(lines)

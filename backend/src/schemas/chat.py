"""Chat, conversation and message schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    agent_id: uuid.UUID | None = None
    knowledge_base_id: uuid.UUID | None = None
    model: str | None = Field(default=None, max_length=100)


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    agent_id: uuid.UUID | None = None
    knowledge_base_id: uuid.UUID | None = None
    model: str | None = Field(default=None, max_length=100)
    is_archived: bool | None = None


class ConversationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    agent_id: uuid.UUID | None
    knowledge_base_id: uuid.UUID | None
    model: str | None
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=32_000)
    use_rag: bool | None = None


class Citation(BaseModel):
    document_id: uuid.UUID
    document_name: str
    chunk_index: int
    score: float
    snippet: str


class TokenUsage(BaseModel):
    provider: str = "unknown"
    model: str = "unknown"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: int = 0


class MessagePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    status: str
    citations: list[Citation] | None = None
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    created_at: datetime


class ChatResponse(BaseModel):
    conversation: ConversationPublic
    user_message: MessagePublic
    assistant_message: MessagePublic
    citations: list[Citation] = Field(default_factory=list)
    usage: TokenUsage

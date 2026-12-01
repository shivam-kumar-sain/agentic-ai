"""Agent and tool schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    system_prompt: str = Field(min_length=1, max_length=8000)
    model: str | None = Field(default=None, max_length=100)
    tools: list[str] = Field(default_factory=list)
    is_public: bool = False


class AgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    system_prompt: str | None = Field(default=None, min_length=1, max_length=8000)
    model: str | None = Field(default=None, max_length=100)
    tools: list[str] | None = None
    is_public: bool | None = None
    is_active: bool | None = None


class AgentPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str
    system_prompt: str
    model: str | None
    tools: list[str]
    is_public: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ToolPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    description: str
    parameters: dict[str, Any]
    is_builtin: bool
    is_enabled: bool


class AgentRunRequest(BaseModel):
    input: str = Field(min_length=1, max_length=32_000)
    conversation_id: uuid.UUID | None = None


class AgentStep(BaseModel):
    step: int
    type: str
    tool: str | None = None
    arguments: dict[str, Any] | None = None
    result: str | None = None
    content: str | None = None


class AgentRunResponse(BaseModel):
    output: str
    steps: list[AgentStep] = Field(default_factory=list)
    model: str
    usage: dict[str, int] = Field(default_factory=dict)
    duration_ms: int


class AgentExecutionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_id: uuid.UUID | None
    conversation_id: uuid.UUID | None
    status: str
    input: str
    output: str | None
    steps: list[dict[str, Any]]
    error: str | None
    prompt_tokens: int
    completion_tokens: int
    duration_ms: int
    created_at: datetime

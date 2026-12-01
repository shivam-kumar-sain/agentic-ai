"""Agent CRUD, execution and tool-calling orchestration."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
from src.agents.orchestrator import AgentOrchestrator
from src.core.exceptions import AgentExecutionError
from src.llm.base import (
    BaseLLMProvider,
    ChatMessage,
    LLMResponse,
    LLMStreamChunk,
    LLMUsage,
    ToolCall,
)
from src.tools.base import ToolContext


class ScriptedLLM(BaseLLMProvider):
    """Replay a fixed list of responses to exercise the tool loop."""

    provider_name = "scripted"
    default_model = "scripted-1"

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[list[ChatMessage]] = []

    async def chat(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        self.calls.append(messages)
        return self._responses.pop(0)

    async def stream(
        self,
        messages: list[ChatMessage],
        *,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        yield LLMStreamChunk(delta="scripted")

    async def health(self) -> tuple[bool, str]:
        return True, "scripted"


async def test_tools_are_seeded_and_agents_expose_default(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    headers = auth_user["headers"]

    tools = await client.get("/api/v1/agents/tools", headers=headers)
    assert tools.status_code == 200
    names = {tool["name"] for tool in tools.json()["data"]}
    assert {"calculator", "current_time", "knowledge_search", "remember_fact"} <= names

    agents = await client.get("/api/v1/agents", headers=headers)
    assert agents.status_code == 200
    default = next(
        agent for agent in agents.json()["data"] if agent["name"] == "General Assistant"
    )
    assert default["is_public"] is True
    assert "calculator" in default["tools"]


async def test_agent_crud_and_execution(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    headers = auth_user["headers"]
    created = await client.post(
        "/api/v1/agents",
        json={
            "name": "Math Bot",
            "description": "Does arithmetic",
            "system_prompt": "You are a precise math assistant.",
            "tools": ["calculator", "current_time"],
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    agent = created.json()["data"]
    agent_id = agent["id"]
    assert agent["tools"] == ["calculator", "current_time"]

    fetched = await client.get(f"/api/v1/agents/{agent_id}", headers=headers)
    assert fetched.status_code == 200

    updated = await client.patch(
        f"/api/v1/agents/{agent_id}",
        json={"description": "Updated description", "is_public": True},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["is_public"] is True

    run = await client.post(
        f"/api/v1/agents/{agent_id}/run",
        json={"input": "What is 2 + 2?"},
        headers=headers,
    )
    assert run.status_code == 200, run.text
    result = run.json()["data"]
    assert result["output"]
    assert result["steps"][-1]["type"] == "answer"
    assert result["usage"]["total_tokens"] > 0
    assert result["model"] == "mock-1"

    executions = await client.get("/api/v1/agents/executions", headers=headers)
    assert executions.status_code == 200
    assert executions.json()["pagination"]["total"] >= 1
    assert executions.json()["data"][0]["status"] == "completed"

    deleted = await client.delete(f"/api/v1/agents/{agent_id}", headers=headers)
    assert deleted.status_code == 200
    missing = await client.get(f"/api/v1/agents/{agent_id}", headers=headers)
    assert missing.status_code == 404


async def test_invalid_tool_rejected(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    response = await client.post(
        "/api/v1/agents",
        json={
            "name": "Broken",
            "system_prompt": "Test",
            "tools": ["does_not_exist"],
        },
        headers=auth_user["headers"],
    )
    assert response.status_code == 422
    assert "does_not_exist" in response.json()["message"]


async def test_agent_modification_is_owner_only(
    client: httpx.AsyncClient,
    auth_user: dict[str, Any],
    second_user: dict[str, Any],
) -> None:
    created = await client.post(
        "/api/v1/agents",
        json={"name": "Private", "system_prompt": "Owner only"},
        headers=auth_user["headers"],
    )
    agent_id = created.json()["data"]["id"]

    hidden = await client.get(
        f"/api/v1/agents/{agent_id}", headers=second_user["headers"]
    )
    assert hidden.status_code == 404

    denied = await client.patch(
        f"/api/v1/agents/{agent_id}",
        json={"name": "Stolen"},
        headers=second_user["headers"],
    )
    assert denied.status_code == 404

    agents = await client.get("/api/v1/agents", headers=second_user["headers"])
    default = next(
        agent for agent in agents.json()["data"] if agent["name"] == "General Assistant"
    )
    public_read = await client.get(
        f"/api/v1/agents/{default['id']}", headers=second_user["headers"]
    )
    assert public_read.status_code == 200

    public_write = await client.patch(
        f"/api/v1/agents/{default['id']}",
        json={"description": "hijacked"},
        headers=second_user["headers"],
    )
    assert public_write.status_code == 403


async def test_orchestrator_executes_tool_then_answers(app: Any) -> None:
    scripted = ScriptedLLM(
        [
            LLMResponse(
                content="",
                model="scripted-1",
                usage=LLMUsage(prompt_tokens=12, completion_tokens=3),
                tool_calls=[
                    ToolCall(
                        id="call-1",
                        name="calculator",
                        arguments={"expression": "(2 + 3) * 4"},
                    )
                ],
            ),
            LLMResponse(
                content="The answer is 20.",
                model="scripted-1",
                usage=LLMUsage(prompt_tokens=20, completion_tokens=6),
            ),
        ]
    )
    container = app.state.container
    orchestrator = AgentOrchestrator(
        scripted, container.tool_registry, container.settings
    )

    result = await orchestrator.run(
        system_prompt="You are helpful.",
        history=[],
        user_input="Calculate (2+3)*4",
        tool_names=["calculator"],
        model=None,
        context=ToolContext(user_id=uuid.uuid4()),
    )

    assert result.output == "The answer is 20."
    assert result.prompt_tokens == 32
    assert result.completion_tokens == 9
    types = [step["type"] for step in result.steps]
    assert types == ["tool_call", "tool_result", "answer"]
    assert result.steps[1]["result"] == "20"
    assert len(scripted.calls) == 2


async def test_tool_registry_rejects_invalid_arguments(app: Any) -> None:
    registry = app.state.container.tool_registry
    context = ToolContext(user_id=uuid.uuid4())

    try:
        await registry.execute("calculator", {"expression": 123}, context)
    except AgentExecutionError as exc:
        assert "Invalid arguments" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("invalid tool arguments were accepted")

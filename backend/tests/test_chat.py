"""Chat completion, streaming SSE and usage accounting."""

from __future__ import annotations

import json
from typing import Any

import httpx


async def _create_conversation(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    **payload: Any,
) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/chat/conversations", json=payload, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def _parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    event_name = ""
    for block in body.split("\n\n"):
        lines = [line for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        data = ""
        for line in lines:
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ").strip()
            elif line.startswith("data: "):
                data = line.removeprefix("data: ").strip()
        if event_name and data:
            events.append((event_name, json.loads(data)))
    return events


async def test_non_streaming_chat_persists_messages_and_usage(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    headers = auth_user["headers"]
    conversation = await _create_conversation(client, headers)
    assert conversation["title"] == "New chat"

    response = await client.post(
        f"/api/v1/chat/conversations/{conversation['id']}/messages",
        json={"content": "How does offline mode work?"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["user_message"]["role"] == "user"
    assert data["assistant_message"]["role"] == "assistant"
    assert "Offline mode is enabled" in data["assistant_message"]["content"]
    assert data["usage"]["total_tokens"] > 0
    assert data["conversation"]["title"] == "How does offline mode work?"

    messages = await client.get(
        f"/api/v1/chat/conversations/{conversation['id']}/messages", headers=headers
    )
    assert messages.status_code == 200
    body = messages.json()
    assert body["pagination"]["total"] == 2
    assert body["data"][0]["status"] == "completed"

    usage = await client.get("/api/v1/usage/summary", headers=headers)
    assert usage.status_code == 200
    summary = usage.json()["data"]
    assert summary["requests"] >= 1
    assert summary["total_tokens"] > 0


async def test_streaming_chat_emits_sse_and_finishes(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    headers = auth_user["headers"]
    conversation = await _create_conversation(client, headers, title="Stream me")

    response = await client.post(
        f"/api/v1/chat/conversations/{conversation['id']}/messages/stream",
        json={"content": "Stream a deterministic answer"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse(response.text)
    names = [name for name, _ in events]
    assert names[0] == "meta"
    assert "token" in names
    assert names[-1] == "done"

    done = events[-1][1]
    assert done["status"] == "completed"
    assert done["usage"]["total_tokens"] > 0
    assert done["message_id"]

    tokens = "".join(
        payload["delta"] for name, payload in events if name == "token"
    )
    assert "deterministic mock response" in tokens

    messages = await client.get(
        f"/api/v1/chat/conversations/{conversation['id']}/messages", headers=headers
    )
    body = messages.json()
    assert body["pagination"]["total"] == 2
    assistant = body["data"][1]
    assert assistant["role"] == "assistant"
    assert assistant["status"] == "completed"
    assert assistant["content"] == tokens


async def test_streaming_rejects_other_users_conversation(
    client: httpx.AsyncClient, auth_user: dict[str, Any], second_user: dict[str, Any]
) -> None:
    conversation = await _create_conversation(client, auth_user["headers"])

    response = await client.post(
        f"/api/v1/chat/conversations/{conversation['id']}/messages/stream",
        json={"content": "Hijack attempt"},
        headers=second_user["headers"],
    )
    assert response.status_code == 404


async def test_empty_message_is_rejected(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    conversation = await _create_conversation(client, auth_user["headers"])

    response = await client.post(
        f"/api/v1/chat/conversations/{conversation['id']}/messages",
        json={"content": ""},
        headers=auth_user["headers"],
    )
    assert response.status_code == 422

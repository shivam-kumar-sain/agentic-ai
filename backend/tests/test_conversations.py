"""Conversation CRUD and per-user isolation."""

from __future__ import annotations

from typing import Any

import httpx

from tests.helpers import register_user


async def test_conversation_lifecycle(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    headers = auth_user["headers"]
    created = await client.post(
        "/api/v1/chat/conversations", json={"title": "Planning"}, headers=headers
    )
    assert created.status_code == 201
    conversation = created.json()["data"]
    conversation_id = conversation["id"]

    listed = await client.get("/api/v1/chat/conversations", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["pagination"]["total"] == 1

    fetched = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=headers
    )
    assert fetched.status_code == 200
    assert fetched.json()["data"]["title"] == "Planning"

    updated = await client.patch(
        f"/api/v1/chat/conversations/{conversation_id}",
        json={"title": "Renamed"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["title"] == "Renamed"

    archived = await client.patch(
        f"/api/v1/chat/conversations/{conversation_id}",
        json={"is_archived": True},
        headers=headers,
    )
    assert archived.status_code == 200
    active_only = await client.get("/api/v1/chat/conversations", headers=headers)
    assert active_only.json()["pagination"]["total"] == 0
    with_archived = await client.get(
        "/api/v1/chat/conversations?include_archived=true", headers=headers
    )
    assert with_archived.json()["pagination"]["total"] == 1

    deleted = await client.delete(
        f"/api/v1/chat/conversations/{conversation_id}", headers=headers
    )
    assert deleted.status_code == 200
    missing = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=headers
    )
    assert missing.status_code == 404


async def test_conversations_are_isolated_between_users(
    client: httpx.AsyncClient, auth_user: dict[str, Any], second_user: dict[str, Any]
) -> None:
    created = await client.post(
        "/api/v1/chat/conversations", json={"title": "Private"}, headers=auth_user["headers"]
    )
    conversation_id = created.json()["data"]["id"]

    forbidden_fetch = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}",
        headers=second_user["headers"],
    )
    assert forbidden_fetch.status_code == 404

    other_list = await client.get(
        "/api/v1/chat/conversations", headers=second_user["headers"]
    )
    assert other_list.json()["pagination"]["total"] == 0

    forbidden_delete = await client.delete(
        f"/api/v1/chat/conversations/{conversation_id}",
        headers=second_user["headers"],
    )
    assert forbidden_delete.status_code == 404

    still_there = await client.get(
        f"/api/v1/chat/conversations/{conversation_id}",
        headers=auth_user["headers"],
    )
    assert still_there.status_code == 200


async def test_invalid_conversation_payload(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    response = await client.post(
        "/api/v1/chat/conversations",
        json={"title": "x" * 300},
        headers=auth_user["headers"],
    )
    assert response.status_code == 422


async def test_unknown_conversation_returns_not_found(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    response = await client.get(
        "/api/v1/chat/conversations/00000000-0000-0000-0000-000000000000",
        headers=auth_user["headers"],
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_two_users_see_only_their_own_chats(client: httpx.AsyncClient) -> None:
    first = await register_user(client)
    second = await register_user(client)

    await client.post(
        "/api/v1/chat/conversations", json={"title": "A"}, headers=first["headers"]
    )
    await client.post(
        "/api/v1/chat/conversations", json={"title": "B"}, headers=second["headers"]
    )

    first_list = await client.get("/api/v1/chat/conversations", headers=first["headers"])
    second_list = await client.get(
        "/api/v1/chat/conversations", headers=second["headers"]
    )
    assert first_list.json()["data"][0]["title"] == "A"
    assert second_list.json()["data"][0]["title"] == "B"

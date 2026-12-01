"""Long-term memory and administrator operations."""

from __future__ import annotations

from typing import Any

import httpx

from tests.helpers import TEST_PASSWORD, register_user


async def test_memory_crud(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    headers = auth_user["headers"]

    created = await client.post(
        "/api/v1/memories",
        json={"content": "Prefers concise answers", "key": "style", "importance": 5},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    memory = created.json()["data"]
    memory_id = memory["id"]
    assert memory["importance"] == 5

    listed = await client.get("/api/v1/memories", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["pagination"]["total"] == 1

    fetched = await client.get(f"/api/v1/memories/{memory_id}", headers=headers)
    assert fetched.status_code == 200

    updated = await client.patch(
        f"/api/v1/memories/{memory_id}",
        json={"content": "Prefers detailed answers"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["content"] == "Prefers detailed answers"

    deleted = await client.delete(f"/api/v1/memories/{memory_id}", headers=headers)
    assert deleted.status_code == 200
    missing = await client.get(f"/api/v1/memories/{memory_id}", headers=headers)
    assert missing.status_code == 404


async def test_memories_are_private(
    client: httpx.AsyncClient, auth_user: dict[str, Any], second_user: dict[str, Any]
) -> None:
    created = await client.post(
        "/api/v1/memories",
        json={"content": "Secret preference"},
        headers=auth_user["headers"],
    )
    memory_id = created.json()["data"]["id"]

    denied = await client.get(
        f"/api/v1/memories/{memory_id}", headers=second_user["headers"]
    )
    assert denied.status_code == 404

    other_list = await client.get("/api/v1/memories", headers=second_user["headers"])
    assert other_list.json()["pagination"]["total"] == 0


async def test_admin_bootstrap_and_user_management(
    client: httpx.AsyncClient, app_factory: Any
) -> None:
    admin_email = "admin@example.com"
    admin_password = "AdminPass!23"
    async with app_factory(
        admin_email=admin_email, admin_password=admin_password
    ) as admin_app:
        transport = httpx.ASGITransport(app=admin_app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as admin_client:
            login = await admin_client.post(
                "/api/v1/auth/login",
                json={"email": admin_email, "password": admin_password},
            )
            assert login.status_code == 200, login.text
            admin_headers = {
                "Authorization": f"Bearer {login.json()['data']['tokens']['access_token']}"
            }

            regular = await register_user(admin_client)
            regular_id = regular["user"]["id"]

            users = await admin_client.get(
                "/api/v1/admin/users?page_size=100", headers=admin_headers
            )
            assert users.status_code == 200
            assert users.json()["pagination"]["total"] >= 2
            assert users.json()["pagination"]["total"] == len(users.json()["data"])

            forbidden = await admin_client.get(
                "/api/v1/admin/users", headers=regular["headers"]
            )
            assert forbidden.status_code == 403

            disabled = await admin_client.patch(
                f"/api/v1/admin/users/{regular_id}/status",
                json={"is_active": False},
                headers=admin_headers,
            )
            assert disabled.status_code == 200
            assert disabled.json()["data"]["is_active"] is False

            blocked_login = await admin_client.post(
                "/api/v1/auth/login",
                json={"email": regular["email"], "password": TEST_PASSWORD},
            )
            assert blocked_login.status_code == 401

            blocked_me = await admin_client.get(
                "/api/v1/auth/me", headers=regular["headers"]
            )
            assert blocked_me.status_code == 401

            self_disable = await admin_client.patch(
                f"/api/v1/admin/users/{login.json()['data']['user']['id']}/status",
                json={"is_active": False},
                headers=admin_headers,
            )
            assert self_disable.status_code == 422

            audit = await admin_client.get(
                "/api/v1/admin/audit-logs?page_size=100", headers=admin_headers
            )
            assert audit.status_code == 200
            assert audit.json()["pagination"]["total"] >= 1
            actions = {log["action"] for log in audit.json()["data"]}
            assert "auth.register" in actions

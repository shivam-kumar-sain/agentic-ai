"""Authentication, JWT rotation and session invalidation tests."""

from __future__ import annotations

import httpx

from tests.helpers import TEST_PASSWORD, register_user


async def test_register_login_and_me(client: httpx.AsyncClient) -> None:
    user = await register_user(client, full_name="Ada Lovelace")

    assert user["user"]["role"] == "user"
    assert user["tokens"]["token_type"] == "bearer"

    me = await client.get("/api/v1/auth/me", headers=user["headers"])
    assert me.status_code == 200
    assert me.json()["data"]["email"] == user["email"]

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": user["email"], "password": TEST_PASSWORD},
    )
    assert login.status_code == 200
    assert login.json()["data"]["tokens"]["access_token"]


async def test_duplicate_registration_and_bad_credentials(
    client: httpx.AsyncClient,
) -> None:
    user = await register_user(client)

    duplicate = await client.post(
        "/api/v1/auth/register",
        json={"email": user["email"], "password": TEST_PASSWORD, "full_name": "Copy"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "conflict"

    wrong = await client.post(
        "/api/v1/auth/login",
        json={"email": user["email"], "password": "WrongPassword1!"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "invalid_credentials"


async def test_weak_password_rejected(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "weak@example.com", "password": "short", "full_name": ""},
    )

    assert response.status_code == 422


async def test_protected_endpoint_requires_bearer_token(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/api/v1/chat/conversations")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_error"


async def test_refresh_rotation_and_replay_detection(
    client: httpx.AsyncClient,
) -> None:
    user = await register_user(client)
    original_refresh = user["tokens"]["refresh_token"]

    refreshed = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": original_refresh}
    )
    assert refreshed.status_code == 200
    rotated = refreshed.json()["data"]
    assert rotated["refresh_token"] != original_refresh

    replay = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": original_refresh}
    )
    assert replay.status_code == 401
    assert "already been used" in replay.json()["message"]

    invalidated = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {rotated['access_token']}"},
    )
    assert invalidated.status_code == 401


async def test_logout_all_sessions_invalidates_access_token(
    client: httpx.AsyncClient,
) -> None:
    user = await register_user(client)

    logout = await client.post(
        "/api/v1/auth/logout",
        json={"all_sessions": True},
        headers=user["headers"],
    )
    assert logout.status_code == 200

    me = await client.get("/api/v1/auth/me", headers=user["headers"])
    assert me.status_code == 401


async def test_garbage_token_rejected(client: httpx.AsyncClient) -> None:
    response = await client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"}
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"

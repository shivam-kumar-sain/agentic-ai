"""Test helpers shared across modules."""

from __future__ import annotations

import uuid
from typing import Any

import httpx

TEST_PASSWORD = "Str0ngPass!23"


async def register_user(
    client: httpx.AsyncClient,
    *,
    email: str | None = None,
    password: str = TEST_PASSWORD,
    full_name: str = "Test User",
) -> dict[str, Any]:
    """Register a user and return tokens plus ready-to-use auth headers."""
    email = email or f"user-{uuid.uuid4().hex}@example.com"
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert response.status_code == 201, response.text
    payload = response.json()["data"]
    return {
        "email": email,
        "password": password,
        "user": payload["user"],
        "tokens": payload["tokens"],
        "headers": {"Authorization": f"Bearer {payload['tokens']['access_token']}"},
    }

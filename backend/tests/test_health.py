"""Health, readiness, root and middleware behaviour."""

from __future__ import annotations

import httpx


async def test_health_returns_envelope_and_request_id(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "healthy"
    assert body["data"]["environment"] == "test"
    assert body["request_id"] == response.headers["X-Request-ID"]
    assert float(response.headers["X-Process-Time-Ms"]) >= 0


async def test_readiness_reports_all_components(client: httpx.AsyncClient) -> None:
    response = await client.get("/ready")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["status"] == "healthy"
    components = {item["name"]: item["status"] for item in data["components"]}
    assert components == {
        "database": "healthy",
        "redis": "disabled",
        "vector_store": "healthy",
        "llm": "healthy",
        "embeddings": "healthy",
    }


async def test_root_and_security_headers(client: httpx.AsyncClient) -> None:
    response = await client.get("/")

    assert response.status_code == 200
    assert response.json()["data"]["api"] == "/api/v1"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]


async def test_request_id_is_echoed(client: httpx.AsyncClient) -> None:
    response = await client.get("/health", headers={"X-Request-ID": "trace-123"})

    assert response.headers["X-Request-ID"] == "trace-123"
    assert response.json()["request_id"] == "trace-123"


async def test_unknown_route_uses_error_envelope(client: httpx.AsyncClient) -> None:
    response = await client.get("/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "not_found"

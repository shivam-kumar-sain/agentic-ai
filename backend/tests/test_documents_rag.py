"""Knowledge base ingestion, retrieval and document isolation."""

from __future__ import annotations

from typing import Any

import httpx

DOCUMENT_TEXT = (
    "France is a country in Europe. Its capital city is Paris. "
    "The Eiffel Tower is located in Paris and is a famous landmark. "
    "French cuisine is known worldwide for its cheese and bread."
)


async def _create_knowledge_base(
    client: httpx.AsyncClient, headers: dict[str, str], name: str = "Facts"
) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/knowledge-bases",
        json={"name": name, "description": "Test knowledge base"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _upload_text(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    knowledge_base_id: str,
    *,
    filename: str = "facts.txt",
    content: str = DOCUMENT_TEXT,
) -> httpx.Response:
    return await client.post(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        files={"file": (filename, content.encode("utf-8"), "text/plain")},
        headers=headers,
    )


async def test_upload_index_and_rag_citations(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    headers = auth_user["headers"]
    knowledge_base = await _create_knowledge_base(client, headers)

    upload = await _upload_text(
        client, headers, knowledge_base["id"], filename="facts.txt"
    )
    assert upload.status_code == 201, upload.text
    upload_data = upload.json()["data"]
    assert upload_data["processing"] == "completed"
    document = upload_data["document"]
    assert document["status"] == "ready"
    assert document["chunk_count"] >= 1
    assert document["error"] is None
    assert document["indexed_at"] is not None

    duplicate = await _upload_text(
        client, headers, knowledge_base["id"], filename="facts-copy.txt"
    )
    assert duplicate.status_code == 409

    documents = await client.get(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents",
        headers=headers,
    )
    assert documents.status_code == 200
    assert documents.json()["pagination"]["total"] == 1

    conversation = await client.post(
        "/api/v1/chat/conversations",
        json={"title": "RAG", "knowledge_base_id": knowledge_base["id"]},
        headers=headers,
    )
    conversation_id = conversation.json()["data"]["id"]

    answer = await client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "What is the capital of France?"},
        headers=headers,
    )
    assert answer.status_code == 200, answer.text
    data = answer.json()["data"]
    assert data["citations"], "expected RAG citations"
    citation = data["citations"][0]
    assert citation["document_name"] == "facts.txt"
    assert "Paris" in citation["snippet"] or "France" in citation["snippet"]
    assert data["assistant_message"]["citations"]


async def test_reindex_and_delete_document(
    client: httpx.AsyncClient, auth_user: dict[str, Any], app: Any
) -> None:
    headers = auth_user["headers"]
    knowledge_base = await _create_knowledge_base(client, headers, name="Reindex")
    upload = await _upload_text(client, headers, knowledge_base["id"])
    document_id = upload.json()["data"]["document"]["id"]

    reindexed = await client.post(
        f"/api/v1/documents/{document_id}/reindex", headers=headers
    )
    assert reindexed.status_code == 200, reindexed.text
    body = reindexed.json()["data"]
    assert body["processing"] == "completed"
    assert body["document"]["status"] == "ready"

    listing = await client.get("/api/v1/documents", headers=headers)
    assert listing.json()["pagination"]["total"] == 1

    deleted = await client.delete(f"/api/v1/documents/{document_id}", headers=headers)
    assert deleted.status_code == 200
    missing = await client.get(f"/api/v1/documents/{document_id}", headers=headers)
    assert missing.status_code == 404

    vector_count = await app.state.container.vector_store.count()
    assert vector_count == 0


async def test_document_isolation_between_users(
    client: httpx.AsyncClient, auth_user: dict[str, Any], second_user: dict[str, Any]
) -> None:
    knowledge_base = await _create_knowledge_base(client, auth_user["headers"])
    upload = await _upload_text(client, auth_user["headers"], knowledge_base["id"])
    document_id = upload.json()["data"]["document"]["id"]

    fetch_kb = await client.get(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}",
        headers=second_user["headers"],
    )
    assert fetch_kb.status_code == 404

    fetch_document = await client.get(
        f"/api/v1/documents/{document_id}", headers=second_user["headers"]
    )
    assert fetch_document.status_code == 404

    upload_denied = await _upload_text(
        client, second_user["headers"], knowledge_base["id"]
    )
    assert upload_denied.status_code == 404

    delete_denied = await client.delete(
        f"/api/v1/documents/{document_id}", headers=second_user["headers"]
    )
    assert delete_denied.status_code == 404


async def test_unsupported_file_type_rejected(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    knowledge_base = await _create_knowledge_base(client, auth_user["headers"])

    response = await client.post(
        f"/api/v1/knowledge-bases/{knowledge_base['id']}/documents",
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
        headers=auth_user["headers"],
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


async def test_document_without_indexable_text_fails_cleanly(
    client: httpx.AsyncClient, auth_user: dict[str, Any]
) -> None:
    knowledge_base = await _create_knowledge_base(client, auth_user["headers"], "Empty")

    response = await _upload_text(
        client, auth_user["headers"], knowledge_base["id"], content="   \n\n  "
    )
    assert response.status_code == 201, response.text
    document = response.json()["data"]["document"]
    assert document["status"] == "failed"
    assert document["error"]

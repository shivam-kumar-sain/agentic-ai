"""Direct repository unit-of-work tests."""

from __future__ import annotations

import uuid
from typing import Any

from src.repositories.conversation_repository import ConversationRepository
from src.repositories.user_repository import UserRepository


async def test_user_repository_roundtrip(app: Any) -> None:
    session_factory = app.state.container.database.session_factory
    email = f"repo-{uuid.uuid4().hex}@example.com"

    async with session_factory() as session:
        users = UserRepository(session)
        user = await users.create(email=email, hashed_password="hash", full_name="Repo")
        await session.commit()
        user_id = user.id

    async with session_factory() as session:
        users = UserRepository(session)
        fetched = await users.get_by_email(email.upper())
        assert fetched is not None
        assert fetched.id == user_id
        assert await users.count() == 1
        assert (await users.list_paginated(offset=0, limit=10))[0].email == email


async def test_conversation_repository_scopes_by_user(app: Any) -> None:
    session_factory = app.state.container.database.session_factory
    owner_id = uuid.uuid4()
    stranger_id = uuid.uuid4()

    async with session_factory() as session:
        conversations = ConversationRepository(session)
        conversation = await conversations.create(
            user_id=owner_id, title="Owned"
        )
        await session.commit()
        conversation_id = conversation.id

    async with session_factory() as session:
        conversations = ConversationRepository(session)
        assert await conversations.get_for_user(conversation_id, owner_id) is not None
        assert await conversations.get_for_user(conversation_id, stranger_id) is None
        assert await conversations.count_for_user(owner_id) == 1
        assert await conversations.count_for_user(stranger_id) == 0
        assert await conversations.list_for_user(
            user_id=stranger_id, offset=0, limit=10
        ) == []

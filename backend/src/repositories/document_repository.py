"""Knowledge base and document persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select

from src.models.knowledge_base import Document, KnowledgeBase
from src.repositories.base import BaseRepository


class KnowledgeBaseRepository(BaseRepository[KnowledgeBase]):
    model = KnowledgeBase

    async def create(
        self, *, user_id: uuid.UUID, name: str, description: str = ""
    ) -> KnowledgeBase:
        knowledge_base = KnowledgeBase(
            user_id=user_id, name=name, description=description
        )
        return await self.add(knowledge_base)

    async def get_for_user(
        self, knowledge_base_id: uuid.UUID, user_id: uuid.UUID
    ) -> KnowledgeBase | None:
        result = await self.session.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id == knowledge_base_id,
                KnowledgeBase.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_name(
        self, *, user_id: uuid.UUID, name: str
    ) -> KnowledgeBase | None:
        result = await self.session.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.user_id == user_id,
                func.lower(KnowledgeBase.name) == name.lower(),
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self, *, user_id: uuid.UUID, offset: int, limit: int
    ) -> list[KnowledgeBase]:
        result = await self.session.execute(
            select(KnowledgeBase)
            .where(KnowledgeBase.user_id == user_id)
            .order_by(KnowledgeBase.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_for_user(self, user_id: uuid.UUID) -> int:
        return int(
            await self.session.scalar(
                select(func.count())
                .select_from(KnowledgeBase)
                .where(KnowledgeBase.user_id == user_id)
            )
            or 0
        )


class DocumentRepository(BaseRepository[Document]):
    model = Document

    async def create(self, **values) -> Document:  # type: ignore[no-untyped-def]
        document = Document(**values)
        return await self.add(document)

    async def get_for_user(
        self, document_id: uuid.UUID, user_id: uuid.UUID
    ) -> Document | None:
        result = await self.session.execute(
            select(Document).where(
                Document.id == document_id, Document.user_id == user_id
            )
        )
        return result.scalar_one_or_none()

    async def find_duplicate(
        self,
        *,
        user_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        sha256: str,
    ) -> Document | None:
        result = await self.session.execute(
            select(Document).where(
                Document.user_id == user_id,
                Document.knowledge_base_id == knowledge_base_id,
                Document.sha256 == sha256,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        *,
        user_id: uuid.UUID,
        offset: int,
        limit: int,
        knowledge_base_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> list[Document]:
        stmt = select(Document).where(Document.user_id == user_id)
        if knowledge_base_id:
            stmt = stmt.where(Document.knowledge_base_id == knowledge_base_id)
        if status:
            stmt = stmt.where(Document.status == status)
        stmt = stmt.order_by(Document.created_at.desc()).offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_for_user(
        self,
        *,
        user_id: uuid.UUID,
        knowledge_base_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(Document)
            .where(Document.user_id == user_id)
        )
        if knowledge_base_id:
            stmt = stmt.where(Document.knowledge_base_id == knowledge_base_id)
        if status:
            stmt = stmt.where(Document.status == status)
        return int(await self.session.scalar(stmt) or 0)

    async def list_for_knowledge_base(
        self, knowledge_base_id: uuid.UUID, user_id: uuid.UUID
    ) -> list[Document]:
        result = await self.session.execute(
            select(Document).where(
                Document.knowledge_base_id == knowledge_base_id,
                Document.user_id == user_id,
            )
        )
        return list(result.scalars().all())

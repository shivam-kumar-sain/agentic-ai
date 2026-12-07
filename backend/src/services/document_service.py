"""Document ingestion, knowledge base and RAG indexing services."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from src.chunking.text_chunker import TextChunker
from src.core.config import Settings
from src.core.exceptions import (
    AppValidationError,
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
)
from src.core.logging import get_logger
from src.embeddings.base import BaseEmbeddingProvider
from src.ingestion.extractors import DocumentExtractor
from src.models.knowledge_base import Document, KnowledgeBase
from src.repositories.document_repository import DocumentRepository, KnowledgeBaseRepository
from src.schemas.document import KnowledgeBaseCreate, KnowledgeBaseUpdate
from src.utils.datetime import utcnow
from src.utils.storage import FileStorage
from src.vectordb.base import BaseVectorStore, VectorRecord

logger = get_logger(__name__)

SessionFactory = async_sessionmaker[AsyncSession]
EMBED_BATCH_SIZE = 64


class DocumentProcessor:
    """Extracts, chunks, embeds and indexes a stored document.

    Runs independently of the request session so it can be executed as a
    background task.
    """

    def __init__(
        self,
        session_factory: SessionFactory,
        settings: Settings,
        embeddings: BaseEmbeddingProvider,
        vector_store: BaseVectorStore,
        extractor: DocumentExtractor,
        chunker: TextChunker,
    ) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.embeddings = embeddings
        self.vector_store = vector_store
        self.extractor = extractor
        self.chunker = chunker

    async def process(self, document_id: uuid.UUID) -> None:
        async with self.session_factory() as session:
            documents = DocumentRepository(session)
            document = await documents.get(document_id)
            if document is None:
                logger.warning("Document %s no longer exists; skipping", document_id)
                return
            storage_path = document.storage_path
            extension = document.extension
            user_id = document.user_id
            knowledge_base_id = document.knowledge_base_id
            document_name = document.original_filename
            document.status = "processing"
            document.error = None
            await session.commit()

        try:
            text = await self.extractor.extract(Path(storage_path), extension)
            chunks = self.chunker.split(text)
            if not chunks:
                raise AppValidationError("The document did not produce any chunks")

            embeddings: list[list[float]] = []
            for start in range(0, len(chunks), EMBED_BATCH_SIZE):
                batch = chunks[start : start + EMBED_BATCH_SIZE]
                embeddings.extend(await self.embeddings.embed_documents(batch))
            if len(embeddings) != len(chunks):
                raise AppValidationError("Embedding generation returned incomplete data")

            await self.vector_store.delete(
                {"document_id": str(document_id), "user_id": str(user_id)}
            )
            records = [
                VectorRecord(
                    id=f"{document_id}:{index}",
                    text=chunk,
                    embedding=embedding,
                    metadata={
                        "document_id": str(document_id),
                        "user_id": str(user_id),
                        "knowledge_base_id": str(knowledge_base_id),
                        "document_name": document_name,
                        "chunk_index": index,
                    },
                )
                for index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=False))
            ]
            await self.vector_store.upsert(records)

            async with self.session_factory() as session:
                documents = DocumentRepository(session)
                document = await documents.get(document_id)
                if document is None:
                    return
                document.status = "ready"
                document.chunk_count = len(chunks)
                document.indexed_at = utcnow()
                document.error = None
                await session.commit()
            logger.info(
                "Indexed document %s (%s chunks)", document_id, len(chunks)
            )
        except Exception as exc:
            logger.exception("Document processing failed for %s", document_id)
            try:
                await self.vector_store.delete(
                    {"document_id": str(document_id), "user_id": str(user_id)}
                )
            except Exception:  # pragma: no cover - best effort cleanup
                logger.warning("Failed to clean partial vectors for %s", document_id)
            async with self.session_factory() as session:
                documents = DocumentRepository(session)
                document = await documents.get(document_id)
                if document is not None:
                    document.status = "failed"
                    document.error = str(exc)[:2000]
                    await session.commit()


class DocumentService:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        storage: FileStorage,
        processor: DocumentProcessor,
        vector_store: BaseVectorStore,
    ) -> None:
        self.session = session
        self.settings = settings
        self.storage = storage
        self.processor = processor
        self.vector_store = vector_store
        self.knowledge_bases = KnowledgeBaseRepository(session)
        self.documents = DocumentRepository(session)

    # ------------------------------------------------------------------
    # Knowledge bases
    # ------------------------------------------------------------------
    async def create_knowledge_base(
        self, user_id: uuid.UUID, payload: KnowledgeBaseCreate
    ) -> KnowledgeBase:
        existing = await self.knowledge_bases.get_by_name(
            user_id=user_id, name=payload.name
        )
        if existing is not None:
            raise ConflictError("A knowledge base with this name already exists")
        knowledge_base = await self.knowledge_bases.create(
            user_id=user_id, name=payload.name.strip(), description=payload.description
        )
        await self.session.commit()
        return knowledge_base

    async def list_knowledge_bases(
        self, user_id: uuid.UUID, *, offset: int, limit: int
    ) -> list[KnowledgeBase]:
        return await self.knowledge_bases.list_for_user(
            user_id=user_id, offset=offset, limit=limit
        )

    async def count_knowledge_bases(self, user_id: uuid.UUID) -> int:
        return await self.knowledge_bases.count_for_user(user_id)

    async def get_knowledge_base(
        self, user_id: uuid.UUID, knowledge_base_id: uuid.UUID
    ) -> KnowledgeBase:
        knowledge_base = await self.knowledge_bases.get_for_user(
            knowledge_base_id, user_id
        )
        if knowledge_base is None:
            raise NotFoundError("Knowledge base not found")
        return knowledge_base

    async def update_knowledge_base(
        self,
        user_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        payload: KnowledgeBaseUpdate,
    ) -> KnowledgeBase:
        knowledge_base = await self.get_knowledge_base(user_id, knowledge_base_id)
        if payload.name is not None and payload.name.lower() != knowledge_base.name.lower():
            existing = await self.knowledge_bases.get_by_name(
                user_id=user_id, name=payload.name
            )
            if existing is not None and existing.id != knowledge_base.id:
                raise ConflictError("A knowledge base with this name already exists")
        for field in payload.model_fields_set:
            if getattr(payload, field) is not None:
                setattr(knowledge_base, field, getattr(payload, field))
        await self.session.commit()
        await self.session.refresh(knowledge_base)
        return knowledge_base

    async def delete_knowledge_base(
        self, user_id: uuid.UUID, knowledge_base_id: uuid.UUID
    ) -> None:
        knowledge_base = await self.get_knowledge_base(user_id, knowledge_base_id)
        documents = await self.documents.list_for_knowledge_base(
            knowledge_base.id, user_id
        )
        try:
            await self.vector_store.delete(
                {
                    "knowledge_base_id": str(knowledge_base.id),
                    "user_id": str(user_id),
                }
            )
        except Exception as exc:
            logger.warning("Vector cleanup failed for knowledge base: %s", exc)
        for document in documents:
            await self.storage.delete(document.storage_path)
        await self.knowledge_bases.delete(knowledge_base)
        await self.session.commit()

    # ------------------------------------------------------------------
    # Documents
    # ------------------------------------------------------------------
    async def upload_document(
        self,
        user_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        upload: UploadFile,
    ) -> Document:
        knowledge_base = await self.get_knowledge_base(user_id, knowledge_base_id)
        stored = await self.storage.save(user_id=user_id, upload=upload)
        duplicate = await self.documents.find_duplicate(
            user_id=user_id,
            knowledge_base_id=knowledge_base.id,
            sha256=stored.sha256,
        )
        if duplicate is not None:
            await self.storage.delete(stored.path)
            raise ConflictError(
                "An identical document already exists in this knowledge base"
            )
        document = await self.documents.create(
            user_id=user_id,
            knowledge_base_id=knowledge_base.id,
            filename=stored.filename,
            original_filename=stored.original_filename,
            content_type=stored.content_type,
            extension=stored.extension,
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            storage_path=str(stored.path),
            status="pending",
        )
        await self.session.commit()
        return document

    async def list_documents(
        self,
        user_id: uuid.UUID,
        *,
        offset: int,
        limit: int,
        knowledge_base_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> list[Document]:
        return await self.documents.list_for_user(
            user_id=user_id,
            offset=offset,
            limit=limit,
            knowledge_base_id=knowledge_base_id,
            status=status,
        )

    async def count_documents(
        self,
        user_id: uuid.UUID,
        *,
        knowledge_base_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> int:
        return await self.documents.count_for_user(
            user_id=user_id, knowledge_base_id=knowledge_base_id, status=status
        )

    async def get_document(
        self, user_id: uuid.UUID, document_id: uuid.UUID
    ) -> Document:
        document = await self.documents.get_for_user(document_id, user_id)
        if document is None:
            raise NotFoundError("Document not found")
        return document

    async def delete_document(
        self, user_id: uuid.UUID, document_id: uuid.UUID
    ) -> None:
        document = await self.get_document(user_id, document_id)
        try:
            await self.vector_store.delete(
                {"document_id": str(document.id), "user_id": str(user_id)}
            )
        except Exception as exc:
            logger.warning("Vector cleanup failed for document %s: %s", document.id, exc)
        await self.storage.delete(document.storage_path)
        await self.documents.delete(document)
        await self.session.commit()

    async def reindex_document(
        self, user_id: uuid.UUID, document_id: uuid.UUID
    ) -> Document:
        document = await self.get_document(user_id, document_id)
        if document.status == "processing":
            raise ConflictError("Document is already being processed")
        try:
            await self.vector_store.delete(
                {"document_id": str(document.id), "user_id": str(user_id)}
            )
        except Exception as exc:
            logger.warning("Vector cleanup failed before reindex: %s", exc)
            raise ServiceUnavailableError("Unable to reset the document index") from exc
        document.status = "pending"
        document.error = None
        document.chunk_count = 0
        document.indexed_at = None
        await self.session.commit()
        # ``updated_at`` is generated by the database, so SQLAlchemy expires the
        # attribute after the UPDATE. Refresh explicitly to keep the response
        # serialisable outside the async greenlet context.
        await self.session.refresh(document)
        return document

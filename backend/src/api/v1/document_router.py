"""Knowledge base and document endpoints."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Query,
    Request,
    UploadFile,
    status,
)

from src.api.deps import PageParams, get_current_user, get_document_service, pagination
from src.models.user import User
from src.schemas.common import PaginationMeta, success_payload
from src.schemas.document import (
    DocumentPublic,
    DocumentUploadResponse,
    KnowledgeBaseCreate,
    KnowledgeBasePublic,
    KnowledgeBaseUpdate,
)
from src.services.document_service import DocumentService

knowledge_bases_router = APIRouter(
    prefix="/knowledge-bases", tags=["Knowledge Bases"]
)
documents_router = APIRouter(prefix="/documents", tags=["Documents"])

DocumentStatusFilter = Literal["pending", "processing", "ready", "failed"]


# ----------------------------------------------------------------------
# Knowledge bases
# ----------------------------------------------------------------------
@knowledge_bases_router.post("", status_code=status.HTTP_201_CREATED)
async def create_knowledge_base(
    payload: KnowledgeBaseCreate,
    request: Request,
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    knowledge_base = await service.create_knowledge_base(user.id, payload)
    return success_payload(
        data=KnowledgeBasePublic.model_validate(knowledge_base).model_dump(mode="json"),
        message="Knowledge base created",
        request=request,
    )


@knowledge_bases_router.get("")
async def list_knowledge_bases(
    request: Request,
    page: PageParams = Depends(pagination),
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    knowledge_bases = await service.list_knowledge_bases(
        user.id, offset=page.offset, limit=page.page_size
    )
    total = await service.count_knowledge_bases(user.id)
    return success_payload(
        data=[
            KnowledgeBasePublic.model_validate(item).model_dump(mode="json")
            for item in knowledge_bases
        ],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


@knowledge_bases_router.get("/{knowledge_base_id}")
async def get_knowledge_base(
    knowledge_base_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    knowledge_base = await service.get_knowledge_base(user.id, knowledge_base_id)
    return success_payload(
        data=KnowledgeBasePublic.model_validate(knowledge_base).model_dump(mode="json"),
        request=request,
    )


@knowledge_bases_router.patch("/{knowledge_base_id}")
async def update_knowledge_base(
    knowledge_base_id: uuid.UUID,
    payload: KnowledgeBaseUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    knowledge_base = await service.update_knowledge_base(
        user.id, knowledge_base_id, payload
    )
    return success_payload(
        data=KnowledgeBasePublic.model_validate(knowledge_base).model_dump(mode="json"),
        message="Knowledge base updated",
        request=request,
    )


@knowledge_bases_router.delete("/{knowledge_base_id}")
async def delete_knowledge_base(
    knowledge_base_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    await service.delete_knowledge_base(user.id, knowledge_base_id)
    return success_payload(message="Knowledge base deleted", request=request)


@knowledge_bases_router.post(
    "/{knowledge_base_id}/documents", status_code=status.HTTP_201_CREATED
)
async def upload_document(
    knowledge_base_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    document = await service.upload_document(user.id, knowledge_base_id, file)
    if service.settings.document_processing_background:
        background_tasks.add_task(service.processor.process, document.id)
        processing = "background"
    else:
        await service.processor.process(document.id)
        await service.session.refresh(document)
        processing = "completed"
    data = DocumentUploadResponse(
        document=DocumentPublic.model_validate(document), processing=processing
    )
    return success_payload(
        data=data.model_dump(mode="json"),
        message="Document uploaded",
        request=request,
    )


@knowledge_bases_router.get("/{knowledge_base_id}/documents")
async def list_knowledge_base_documents(
    knowledge_base_id: uuid.UUID,
    request: Request,
    page: PageParams = Depends(pagination),
    status_filter: DocumentStatusFilter | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    await service.get_knowledge_base(user.id, knowledge_base_id)
    documents = await service.list_documents(
        user.id,
        offset=page.offset,
        limit=page.page_size,
        knowledge_base_id=knowledge_base_id,
        status=status_filter,
    )
    total = await service.count_documents(
        user.id, knowledge_base_id=knowledge_base_id, status=status_filter
    )
    return success_payload(
        data=[
            DocumentPublic.model_validate(document).model_dump(mode="json")
            for document in documents
        ],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


# ----------------------------------------------------------------------
# Documents
# ----------------------------------------------------------------------
@documents_router.get("")
async def list_documents(
    request: Request,
    page: PageParams = Depends(pagination),
    knowledge_base_id: uuid.UUID | None = Query(default=None),
    status_filter: DocumentStatusFilter | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    documents = await service.list_documents(
        user.id,
        offset=page.offset,
        limit=page.page_size,
        knowledge_base_id=knowledge_base_id,
        status=status_filter,
    )
    total = await service.count_documents(
        user.id, knowledge_base_id=knowledge_base_id, status=status_filter
    )
    return success_payload(
        data=[
            DocumentPublic.model_validate(document).model_dump(mode="json")
            for document in documents
        ],
        request=request,
        pagination=PaginationMeta.build(
            page=page.page, page_size=page.page_size, total=total
        ),
    )


@documents_router.get("/{document_id}")
async def get_document(
    document_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    document = await service.get_document(user.id, document_id)
    return success_payload(
        data=DocumentPublic.model_validate(document).model_dump(mode="json"),
        request=request,
    )


@documents_router.delete("/{document_id}")
async def delete_document(
    document_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    await service.delete_document(user.id, document_id)
    return success_payload(message="Document deleted", request=request)


@documents_router.post("/{document_id}/reindex")
async def reindex_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    request: Request,
    user: User = Depends(get_current_user),
    service: DocumentService = Depends(get_document_service),
) -> dict:
    document = await service.reindex_document(user.id, document_id)
    if service.settings.document_processing_background:
        background_tasks.add_task(service.processor.process, document.id)
        processing = "background"
    else:
        await service.processor.process(document.id)
        await service.session.refresh(document)
        processing = "completed"
    return success_payload(
        data={
            "document": DocumentPublic.model_validate(document).model_dump(mode="json"),
            "processing": processing,
        },
        message="Document re-indexing started",
        request=request,
    )

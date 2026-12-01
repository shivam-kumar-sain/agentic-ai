"""Reusable FastAPI dependencies (composition wiring)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import Settings
from src.core.container import Container
from src.core.context import set_user_id
from src.core.exceptions import AuthenticationError, AuthorizationError
from src.models.user import User
from src.services.agent_service import AgentService
from src.services.auth_service import AuthService
from src.services.chat_service import ChatService
from src.services.document_service import DocumentService
from src.services.memory_service import MemoryService
from src.services.usage_service import UsageService

_bearer = HTTPBearer(auto_error=False)


def get_container(request: Request) -> Container:
    return request.app.state.container


def get_settings(container: Container = Depends(get_container)) -> Settings:
    return container.settings


async def get_session(
    container: Container = Depends(get_container),
) -> AsyncIterator[AsyncSession]:
    async with container.database.session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


@dataclass(frozen=True)
class PageParams:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def pagination(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


@dataclass(frozen=True)
class ClientMeta:
    ip_address: str | None
    user_agent: str | None


def client_meta(request: Request) -> ClientMeta:
    client = request.client
    return ClientMeta(
        ip_address=client.host if client else None,
        user_agent=request.headers.get("user-agent"),
    )


def get_auth_service(
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> AuthService:
    return AuthService(session, settings)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("A bearer token is required")
    service = AuthService(session, settings)
    user = await service.authenticate_access_token(credentials.credentials)
    request.state.user_id = str(user.id)
    set_user_id(str(user.id))
    return user


async def get_current_admin(
    user: User = Depends(get_current_user),
) -> User:
    if user.role != "admin":
        raise AuthorizationError("Administrator privileges are required")
    return user


def get_chat_service(
    session: AsyncSession = Depends(get_session),
    container: Container = Depends(get_container),
) -> ChatService:
    return ChatService(
        session=session,
        settings=container.settings,
        llm=container.llm,
        orchestrator=container.orchestrator,
        registry=container.tool_registry,
        retriever=container.retriever,
        session_factory=container.database.session_factory,
    )


def get_document_service(
    session: AsyncSession = Depends(get_session),
    container: Container = Depends(get_container),
) -> DocumentService:
    return DocumentService(
        session=session,
        settings=container.settings,
        storage=container.storage,
        processor=container.processor,
        vector_store=container.vector_store,
    )


def get_agent_service(
    session: AsyncSession = Depends(get_session),
    container: Container = Depends(get_container),
) -> AgentService:
    return AgentService(
        session=session,
        settings=container.settings,
        registry=container.tool_registry,
        orchestrator=container.orchestrator,
    )


def get_memory_service(
    session: AsyncSession = Depends(get_session),
) -> MemoryService:
    return MemoryService(session)


def get_usage_service(
    session: AsyncSession = Depends(get_session),
) -> UsageService:
    return UsageService(session)


def get_admin_service(
    session: AsyncSession = Depends(get_session),
):
    from src.services.admin_service import AdminService

    return AdminService(session)

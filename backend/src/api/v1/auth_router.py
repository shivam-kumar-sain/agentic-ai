"""Authentication endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status

from src.api.deps import (
    ClientMeta,
    client_meta,
    get_auth_service,
    get_current_user,
)
from src.models.user import User
from src.schemas.auth import (
    AuthResponse,
    LogoutRequest,
    RefreshRequest,
    TokenPair,
    UserLogin,
    UserPublic,
    UserRegister,
)
from src.schemas.common import success_payload
from src.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserRegister,
    request: Request,
    meta: ClientMeta = Depends(client_meta),
    service: AuthService = Depends(get_auth_service),
) -> dict:
    user, tokens = await service.register(
        payload, ip_address=meta.ip_address, user_agent=meta.user_agent
    )
    data = AuthResponse(user=UserPublic.model_validate(user), tokens=tokens)
    return success_payload(
        data=data.model_dump(mode="json"),
        message="Registration successful",
        request=request,
    )


@router.post("/login")
async def login(
    payload: UserLogin,
    request: Request,
    meta: ClientMeta = Depends(client_meta),
    service: AuthService = Depends(get_auth_service),
) -> dict:
    user, tokens = await service.login(
        payload, ip_address=meta.ip_address, user_agent=meta.user_agent
    )
    data = AuthResponse(user=UserPublic.model_validate(user), tokens=tokens)
    return success_payload(
        data=data.model_dump(mode="json"),
        message="Login successful",
        request=request,
    )


@router.post("/refresh")
async def refresh(
    payload: RefreshRequest,
    request: Request,
    meta: ClientMeta = Depends(client_meta),
    service: AuthService = Depends(get_auth_service),
) -> dict:
    tokens: TokenPair = await service.refresh(
        payload.refresh_token,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    return success_payload(
        data=tokens.model_dump(mode="json"),
        message="Token refreshed",
        request=request,
    )


@router.post("/logout")
async def logout(
    request: Request,
    payload: LogoutRequest | None = None,
    user: User = Depends(get_current_user),
    meta: ClientMeta = Depends(client_meta),
    service: AuthService = Depends(get_auth_service),
) -> dict:
    await service.logout(
        user,
        refresh_token=payload.refresh_token if payload else None,
        all_sessions=payload.all_sessions if payload else False,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )
    return success_payload(message="Logged out", request=request)


@router.get("/me")
async def me(
    request: Request, user: User = Depends(get_current_user)
) -> dict:
    return success_payload(
        data=UserPublic.model_validate(user).model_dump(mode="json"),
        request=request,
    )

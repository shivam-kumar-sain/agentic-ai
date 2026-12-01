"""Authentication service."""

from __future__ import annotations

import uuid

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.config import Settings
from src.core.exceptions import (
    AuthenticationError,
    ConflictError,
    InvalidCredentialsError,
    TokenError,
)
from src.core.logging import get_logger
from src.core.security import ACCESS_TOKEN_TYPE, REFRESH_TOKEN_TYPE, SecurityManager, TokenBundle
from src.models.user import User
from src.repositories.token_repository import RefreshTokenRepository
from src.repositories.usage_repository import AuditLogRepository
from src.repositories.user_repository import UserRepository
from src.schemas.auth import TokenPair, UserLogin, UserRegister
from src.utils.datetime import as_utc, utcnow

logger = get_logger(__name__)


class AuthService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.security = SecurityManager(settings)
        self.users = UserRepository(session)
        self.tokens = RefreshTokenRepository(session)
        self.audit = AuditLogRepository(session)

    # ------------------------------------------------------------------
    # Registration / login
    # ------------------------------------------------------------------
    async def register(
        self,
        payload: UserRegister,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[User, TokenPair]:
        if len(payload.password.encode("utf-8")) > 72:
            raise ConflictError("Password must not exceed 72 bytes")
        if len(payload.password) < self.settings.password_min_length:
            raise ConflictError(
                f"Password must be at least {self.settings.password_min_length} characters"
            )
        existing = await self.users.get_by_email(payload.email)
        if existing is not None:
            raise ConflictError("An account with this email already exists")

        hashed = await run_in_threadpool(self.security.hash_password, payload.password)
        user = await self.users.create(
            email=str(payload.email),
            hashed_password=hashed,
            full_name=payload.full_name.strip(),
        )
        tokens, _ = await self._issue_tokens(user)
        await self._audit(
            user_id=user.id,
            action="auth.register",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self.session.commit()
        return user, tokens

    async def login(
        self,
        payload: UserLogin,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[User, TokenPair]:
        user = await self.users.get_by_email(str(payload.email))
        if user is None:
            # Constant-ish time: still perform a hash check on a dummy value.
            self.security.verify_password(payload.password, "$2b$12$" + "x" * 53)
            logger.warning("Login failed for unknown email from %s", ip_address)
            raise InvalidCredentialsError()
        if not await run_in_threadpool(
            self.security.verify_password, payload.password, user.hashed_password
        ):
            logger.warning("Login failed for user %s from %s", user.id, ip_address)
            raise InvalidCredentialsError()
        if not user.is_active:
            raise AuthenticationError("This account is disabled")

        user.last_login_at = utcnow()
        tokens, _ = await self._issue_tokens(user)
        await self._audit(
            user_id=user.id,
            action="auth.login",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self.session.commit()
        return user, tokens

    # ------------------------------------------------------------------
    # Refresh / logout
    # ------------------------------------------------------------------
    async def refresh(
        self,
        refresh_token: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> TokenPair:
        payload = self.security.decode_token(
            refresh_token, expected_type=REFRESH_TOKEN_TYPE
        )
        try:
            user_id = uuid.UUID(str(payload["sub"]))
        except (KeyError, ValueError) as exc:
            raise TokenError() from exc
        jti = str(payload.get("jti", ""))

        user = await self.users.get(user_id)
        if user is None or not user.is_active:
            raise TokenError("Account is unavailable")
        if int(payload.get("ver", -1)) != user.token_version:
            raise TokenError("Token has been invalidated")

        stored = await self.tokens.get_by_jti(jti)
        if stored is None:
            raise TokenError("Refresh token is not recognised")
        if stored.revoked_at is not None:
            # Possible token replay: invalidate every session for the user.
            await self.tokens.revoke_all_for_user(user.id)
            user.token_version += 1
            await self.session.commit()
            logger.warning("Refresh token replay detected for user %s", user.id)
            raise TokenError("Refresh token has already been used")
        stored_expiry = as_utc(stored.expires_at)
        if stored_expiry is not None and stored_expiry <= utcnow():
            raise TokenError("Refresh token has expired")

        tokens, refresh_jti = await self._issue_tokens(user)
        await self.tokens.revoke(stored, replaced_by_jti=refresh_jti)
        await self._audit(
            user_id=user.id,
            action="auth.refresh",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self.session.commit()
        return tokens

    async def logout(
        self,
        user: User,
        *,
        refresh_token: str | None = None,
        all_sessions: bool = False,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        if all_sessions:
            await self.tokens.revoke_all_for_user(user.id)
            user.token_version += 1
        elif refresh_token:
            try:
                payload = self.security.decode_token(
                    refresh_token, expected_type=REFRESH_TOKEN_TYPE
                )
            except AuthenticationError:
                payload = None
            if payload and str(payload.get("sub")) == str(user.id):
                stored = await self.tokens.get_by_jti(str(payload.get("jti", "")))
                if stored and stored.revoked_at is None:
                    await self.tokens.revoke(stored)
        else:
            await self.tokens.revoke_all_for_user(user.id)

        await self._audit(
            user_id=user.id,
            action="auth.logout",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self.session.commit()

    # ------------------------------------------------------------------
    # Token validation
    # ------------------------------------------------------------------
    async def authenticate_access_token(self, token: str) -> User:
        payload = self.security.decode_token(token, expected_type=ACCESS_TOKEN_TYPE)
        try:
            user_id = uuid.UUID(str(payload["sub"]))
        except (KeyError, ValueError) as exc:
            raise TokenError() from exc
        user = await self.users.get(user_id)
        if user is None:
            raise TokenError("Account no longer exists")
        if not user.is_active:
            raise AuthenticationError("This account is disabled")
        if int(payload.get("ver", -1)) != user.token_version:
            raise TokenError("Token has been invalidated")
        return user

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    async def _issue_tokens(self, user: User) -> tuple[TokenPair, str]:
        access: TokenBundle = self.security.create_access_token(
            user_id=user.id, role=user.role, token_version=user.token_version
        )
        refresh: TokenBundle = self.security.create_refresh_token(
            user_id=user.id, role=user.role, token_version=user.token_version
        )
        await self.tokens.create(
            user_id=user.id, jti=refresh.jti, expires_at=refresh.expires_at
        )
        return (
            TokenPair(
                access_token=access.token,
                refresh_token=refresh.token,
                expires_in=self.settings.access_token_expire_minutes * 60,
            ),
            refresh.jti,
        )

    async def _audit(
        self,
        *,
        user_id: uuid.UUID | None,
        action: str,
        resource_type: str | None = None,
        resource_id: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        await self.audit.create(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:512] or None,
        )


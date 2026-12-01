"""Password hashing and JWT token utilities."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from src.core.config import Settings
from src.core.exceptions import TokenError, TokenExpiredError

ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"
MAX_BCRYPT_BYTES = 72


@dataclass(frozen=True)
class TokenBundle:
    token: str
    jti: str
    expires_at: datetime


class SecurityManager:
    """Encapsulates password hashing and JWT creation/validation."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    # ------------------------------------------------------------------
    # Passwords
    # ------------------------------------------------------------------
    def hash_password(self, password: str) -> str:
        raw = password.encode("utf-8")
        if len(raw) > MAX_BCRYPT_BYTES:
            raise ValueError("Password must not exceed 72 bytes")
        salt = bcrypt.gensalt(rounds=self._settings.bcrypt_rounds)
        return bcrypt.hashpw(raw, salt).decode("utf-8")

    def verify_password(self, password: str, hashed_password: str) -> bool:
        raw = password.encode("utf-8")
        if len(raw) > MAX_BCRYPT_BYTES:
            return False
        try:
            return bcrypt.checkpw(raw, hashed_password.encode("utf-8"))
        except (ValueError, TypeError):
            return False

    # ------------------------------------------------------------------
    # Tokens
    # ------------------------------------------------------------------
    def _base_claims(
        self,
        *,
        user_id: uuid.UUID,
        role: str,
        token_version: int,
        token_type: str,
        ttl: timedelta,
    ) -> tuple[dict[str, Any], str, datetime]:
        now = datetime.now(UTC)
        expires_at = now + ttl
        jti = uuid.uuid4().hex
        claims: dict[str, Any] = {
            "sub": str(user_id),
            "role": role,
            "ver": token_version,
            "type": token_type,
            "jti": jti,
            "iss": self._settings.jwt_issuer,
            "iat": now,
            "exp": expires_at,
        }
        return claims, jti, expires_at

    def create_access_token(
        self, *, user_id: uuid.UUID, role: str, token_version: int
    ) -> TokenBundle:
        claims, jti, expires_at = self._base_claims(
            user_id=user_id,
            role=role,
            token_version=token_version,
            token_type=ACCESS_TOKEN_TYPE,
            ttl=timedelta(minutes=self._settings.access_token_expire_minutes),
        )
        token = jwt.encode(
            claims,
            self._settings.jwt_secret_key,
            algorithm=self._settings.jwt_algorithm,
        )
        return TokenBundle(token=token, jti=jti, expires_at=expires_at)

    def create_refresh_token(
        self, *, user_id: uuid.UUID, role: str, token_version: int
    ) -> TokenBundle:
        claims, jti, expires_at = self._base_claims(
            user_id=user_id,
            role=role,
            token_version=token_version,
            token_type=REFRESH_TOKEN_TYPE,
            ttl=timedelta(days=self._settings.refresh_token_expire_days),
        )
        token = jwt.encode(
            claims,
            self._settings.jwt_secret_key,
            algorithm=self._settings.jwt_algorithm,
        )
        return TokenBundle(token=token, jti=jti, expires_at=expires_at)

    def decode_token(self, token: str, *, expected_type: str | None = None) -> dict[str, Any]:
        try:
            payload = jwt.decode(
                token,
                self._settings.jwt_secret_key,
                algorithms=[self._settings.jwt_algorithm],
                issuer=self._settings.jwt_issuer,
                options={"require": ["exp", "iat", "sub", "type", "jti"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise TokenExpiredError() from exc
        except jwt.PyJWTError as exc:
            raise TokenError() from exc

        if expected_type and payload.get("type") != expected_type:
            raise TokenError("Incorrect token type")
        return payload

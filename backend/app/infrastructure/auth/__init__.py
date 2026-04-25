"""Auth middleware: verifica Firebase ID tokens y chequea la allowlist."""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import ExpiredSignatureError, JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.dtos import UserDTO
from app.core.config import get_settings
from app.core.exceptions import AuthError
from app.core.logging import get_logger
from app.infrastructure.db.database import get_session

log = get_logger(__name__)
_bearer = HTTPBearer(auto_error=True)

_GOOGLE_CERTS_URL = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"
_jwks_cache: dict[str, Any] = {}
_jwks_fetched_at: float = 0.0
_JWK_TTL = 3600


async def _get_firebase_public_keys() -> dict[str, str]:
    global _jwks_cache, _jwks_fetched_at
    now = time.monotonic()
    if _jwks_cache and (now - _jwks_fetched_at) < _JWK_TTL:
        return _jwks_cache
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(_GOOGLE_CERTS_URL)
        resp.raise_for_status()
        _jwks_cache = resp.json()
        _jwks_fetched_at = now
        log.info("firebase_jwks_refreshed", key_count=len(_jwks_cache))
    return _jwks_cache


async def verify_firebase_token(token: str) -> dict:
    settings = get_settings()
    try:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
    except JWTError as e:
        raise AuthError(f"Token malformado: {e}")

    keys = await _get_firebase_public_keys()
    cert_pem = keys.get(kid)
    if not cert_pem:
        global _jwks_fetched_at
        _jwks_fetched_at = 0.0
        keys = await _get_firebase_public_keys()
        cert_pem = keys.get(kid)
    if not cert_pem:
        raise AuthError("kid no encontrado en JWKs de Firebase")

    project_id = settings.gcp_project_id
    try:
        payload = jwt.decode(
            token, cert_pem, algorithms=["RS256"],
            audience=project_id,
            issuer=f"https://securetoken.google.com/{project_id}",
            options={"verify_exp": True},
        )
    except ExpiredSignatureError:
        raise AuthError("Token expirado")
    except JWTError as e:
        raise AuthError(f"Token inválido: {e}")
    return payload


class AllowlistCache:
    def __init__(self, refresh_interval: int = 60):
        self._interval = refresh_interval
        self._cache: dict[str, str] = {}
        self._last_refresh: float = 0.0
        self._lock = asyncio.Lock()

    async def is_allowed(self, email: str, session: AsyncSession) -> str | None:
        email = email.lower()
        await self._maybe_refresh(session)
        return self._cache.get(email)

    async def force_refresh(self, session: AsyncSession) -> None:
        async with self._lock:
            await self._do_refresh(session)

    async def _maybe_refresh(self, session: AsyncSession) -> None:
        now = time.monotonic()
        if (now - self._last_refresh) >= self._interval:
            async with self._lock:
                if (now - self._last_refresh) >= self._interval:
                    await self._do_refresh(session)

    async def _do_refresh(self, session: AsyncSession) -> None:
        from app.infrastructure.db.repositories import AllowlistRepository
        repo = AllowlistRepository(session)
        entries = await repo.get_all_active()
        self._cache = {e.email.lower(): e.role for e in entries}
        self._last_refresh = time.monotonic()
        log.info("allowlist_cache_refreshed", count=len(self._cache))


_allowlist_cache: AllowlistCache | None = None


def get_allowlist_cache() -> AllowlistCache:
    global _allowlist_cache
    if _allowlist_cache is None:
        settings = get_settings()
        _allowlist_cache = AllowlistCache(refresh_interval=settings.allowlist_refresh_interval)
    return _allowlist_cache


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> UserDTO:
    token = credentials.credentials
    try:
        payload = await verify_firebase_token(token)
    except AuthError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

    email: str = payload.get("email", "").lower()
    if not email:
        raise HTTPException(status_code=401, detail="Token sin campo email")

    cache = get_allowlist_cache()
    role = await cache.is_allowed(email, session)
    if role is None:
        raise HTTPException(status_code=403, detail="Email no autorizado")

    from app.infrastructure.db.repositories import UserRepository
    user_repo = UserRepository(session)
    user = await user_repo.upsert_on_login(
        email, payload.get("name", email), payload.get("picture"), role
    )
    return user


async def require_admin(current_user: UserDTO = Depends(get_current_user)) -> UserDTO:
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Se requiere rol admin")
    return current_user

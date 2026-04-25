"""Caso de uso: gestión de la allowlist (admin)."""
from __future__ import annotations
from uuid import UUID

from ..interfaces import IAllowlistRepository
from ..dtos import AllowedUserDTO
from ...core.exceptions import AdminRequiredError, ConflictError, NotFoundError
from ...core.logging import get_logger

log = get_logger(__name__)


class ManageAllowlist:
    def __init__(self, repo: IAllowlistRepository):
        self._repo = repo

    async def list_all(self) -> list[AllowedUserDTO]:
        return await self._repo.list_all()

    async def add(self, email: str, role: str, admin_email: str) -> AllowedUserDTO:
        email = email.strip().lower()
        if role not in ("admin", "user"):
            raise ValueError("role debe ser 'admin' o 'user'")
        result = await self._repo.add(email, role, admin_email)
        log.info("allowlist_add", email=email, role=role, by=admin_email)
        return result

    async def deactivate(self, email: str, admin_email: str) -> None:
        email = email.strip().lower()
        await self._repo.deactivate(email)
        log.info("allowlist_deactivate", email=email, by=admin_email)

    async def reload(self) -> list[AllowedUserDTO]:
        """Fuerza re-lectura de la DB (útil para tests y recarga manual)."""
        return await self._repo.get_all_active()

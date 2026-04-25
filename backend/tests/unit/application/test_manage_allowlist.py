"""Tests unitarios de ManageAllowlist."""
from __future__ import annotations

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.application.dtos import AllowedUserDTO
from app.application.use_cases.manage_allowlist import ManageAllowlist
from app.core.exceptions import ConflictError, NotFoundError


def _make_entry(email="test@example.com", role="user", active=True) -> AllowedUserDTO:
    return AllowedUserDTO(
        email=email, role=role, is_active=active,
        added_at=datetime.utcnow(), added_by_email="admin@example.com",
    )


@pytest.fixture
def mock_repo():
    repo = AsyncMock()
    return repo


@pytest.fixture
def use_case(mock_repo):
    return ManageAllowlist(mock_repo)


# ── list_all ──────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_all_returns_entries(use_case, mock_repo):
    entries = [_make_entry("a@x.com"), _make_entry("b@x.com")]
    mock_repo.list_all.return_value = entries
    result = await use_case.list_all()
    assert len(result) == 2
    mock_repo.list_all.assert_awaited_once()


# ── add ───────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_add_normalizes_email(use_case, mock_repo):
    entry = _make_entry("NEW@EXAMPLE.COM")
    mock_repo.add.return_value = entry
    result = await use_case.add("  NEW@EXAMPLE.COM  ", "user", "admin@x.com")
    mock_repo.add.assert_awaited_once_with("new@example.com", "user", "admin@x.com")


@pytest.mark.asyncio
async def test_add_invalid_role_raises(use_case, mock_repo):
    with pytest.raises(ValueError, match="role debe ser"):
        await use_case.add("x@x.com", "superuser", "admin@x.com")
    mock_repo.add.assert_not_awaited()


@pytest.mark.asyncio
async def test_add_conflict_propagates(use_case, mock_repo):
    mock_repo.add.side_effect = ConflictError("ya existe")
    with pytest.raises(ConflictError):
        await use_case.add("x@x.com", "user", "admin@x.com")


# ── deactivate ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_deactivate_normalizes_email(use_case, mock_repo):
    mock_repo.deactivate.return_value = None
    await use_case.deactivate("  USER@EXAMPLE.COM  ", "admin@x.com")
    mock_repo.deactivate.assert_awaited_once_with("user@example.com")


@pytest.mark.asyncio
async def test_deactivate_not_found_propagates(use_case, mock_repo):
    mock_repo.deactivate.side_effect = NotFoundError("no existe")
    with pytest.raises(NotFoundError):
        await use_case.deactivate("unknown@x.com", "admin@x.com")


# ── reload ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_reload_calls_get_all_active(use_case, mock_repo):
    mock_repo.get_all_active.return_value = []
    result = await use_case.reload()
    mock_repo.get_all_active.assert_awaited_once()
    assert result == []

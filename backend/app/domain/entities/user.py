from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass
class User:
    id: UUID
    email: str
    display_name: str
    avatar_url: str | None
    role: str               # 'admin' | 'user'
    created_at: datetime
    updated_at: datetime


@dataclass
class AllowedUser:
    email: str
    role: str
    is_active: bool
    added_at: datetime
    added_by_email: str | None = None
    revoked_at: datetime | None = None
    notes: str | None = None

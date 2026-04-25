"""DTOs — objetos de transferencia entre capas."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass
class UserDTO:
    id: UUID
    email: str
    display_name: str
    avatar_url: str | None
    role: str


@dataclass
class AllowedUserDTO:
    email: str
    role: str
    is_active: bool
    added_at: datetime
    added_by_email: str | None = None
    revoked_at: datetime | None = None
    notes: str | None = None


@dataclass
class JobDTO:
    id: UUID
    user_id: UUID
    type: str
    status: str
    total_items: int
    completed_items: int
    failed_items: int
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


@dataclass
class JobItemDTO:
    id: UUID
    job_id: UUID
    user_id: UUID
    source_url: str
    status: str
    gcs_video_path: str | None
    attempts: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime


@dataclass
class VideoDTO:
    id: UUID
    user_id: UUID
    job_item_id: UUID
    category_id: int
    source_url: str
    gcs_video_path: str
    summary: str
    transcription: str
    duration_seconds: int
    size_bytes: int
    created_at: datetime
    signed_url: str | None = None    # generado bajo demanda


@dataclass
class BookDTO:
    id: UUID
    title_normalized: str
    title: str
    author: str
    amazon_url: str
    created_at: datetime


@dataclass
class CategoryDTO:
    id: int
    code: str
    display_name: str
    icon_class: str
    sort_order: int
    video_count: int = 0

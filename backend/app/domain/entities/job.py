from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass
class Job:
    id: UUID
    user_id: UUID
    type: str               # 'single' | 'batch'
    status: str             # 'pending' | 'processing' | 'completed' | 'failed' | 'cancelled'
    total_items: int
    completed_items: int = 0
    failed_items: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None


@dataclass
class JobItem:
    id: UUID
    job_id: UUID
    user_id: UUID
    source_url: str
    status: str             # 'pending' | 'processing' | 'completed' | 'failed'
    gcs_video_path: str | None = None
    attempts: int = 0
    error_message: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

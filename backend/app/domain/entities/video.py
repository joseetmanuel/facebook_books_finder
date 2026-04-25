from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass
class Video:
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
    created_at: datetime = field(default_factory=datetime.utcnow)

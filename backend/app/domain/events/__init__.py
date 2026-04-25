from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass
class JobEnqueued:
    job_id: UUID
    user_id: UUID
    total_items: int
    occurred_at: datetime


@dataclass
class VideoProcessed:
    job_item_id: UUID
    video_id: UUID
    user_id: UUID
    books_found: int
    occurred_at: datetime


@dataclass
class FalseSuccessDetected:
    """Se persiste en alerts_pending cuando la validación post-download falla."""
    job_item_id: UUID
    source_url: str
    user_id: UUID
    error_detail: str
    occurred_at: datetime

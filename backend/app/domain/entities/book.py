from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID


@dataclass
class Book:
    id: UUID
    title_normalized: str   # lowercase stripped — UNIQUE constraint
    title: str
    author: str
    amazon_url: str
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Category:
    id: int
    code: str
    display_name: str
    icon_class: str
    sort_order: int

"""Interfaces de repositorio — implementaciones en infrastructure/db."""
from __future__ import annotations
from abc import ABC, abstractmethod
from uuid import UUID
from ..dtos import (
    UserDTO, AllowedUserDTO, JobDTO, JobItemDTO,
    VideoDTO, BookDTO, CategoryDTO,
)


class IUserRepository(ABC):
    @abstractmethod
    async def get_by_email(self, email: str) -> UserDTO | None: ...
    @abstractmethod
    async def upsert_on_login(self, email: str, display_name: str, avatar_url: str | None, role: str) -> UserDTO: ...


class IAllowlistRepository(ABC):
    @abstractmethod
    async def get_all_active(self) -> list[AllowedUserDTO]: ...
    @abstractmethod
    async def add(self, email: str, role: str, added_by_email: str) -> AllowedUserDTO: ...
    @abstractmethod
    async def deactivate(self, email: str) -> None: ...
    @abstractmethod
    async def list_all(self) -> list[AllowedUserDTO]: ...


class IJobRepository(ABC):
    @abstractmethod
    async def create(self, user_id: UUID, type_: str, total_items: int) -> JobDTO: ...
    @abstractmethod
    async def get(self, job_id: UUID, user_id: UUID) -> JobDTO | None: ...
    @abstractmethod
    async def list_for_user(self, user_id: UUID, page: int, page_size: int) -> list[JobDTO]: ...
    @abstractmethod
    async def create_items(self, job_id: UUID, user_id: UUID, urls: list[str]) -> list[JobItemDTO]: ...
    @abstractmethod
    async def get_item(self, item_id: UUID) -> JobItemDTO | None: ...
    @abstractmethod
    async def get_items(self, job_id: UUID, user_id: UUID) -> list[JobItemDTO]: ...
    @abstractmethod
    async def update_item_status(self, item_id: UUID, status: str, error: str | None = None) -> None: ...
    @abstractmethod
    async def increment_job_counter(self, job_id: UUID, field: str) -> None: ...
    @abstractmethod
    async def cancel_job(self, job_id: UUID, user_id: UUID) -> None: ...


class IVideoRepository(ABC):
    @abstractmethod
    async def list_for_user(
        self, user_id: UUID,
        category_id: int | None, q: str | None,
        page: int, page_size: int,
    ) -> list[VideoDTO]: ...
    @abstractmethod
    async def get(self, video_id: UUID, user_id: UUID) -> VideoDTO | None: ...
    @abstractmethod
    async def delete(self, video_id: UUID, user_id: UUID) -> str | None: ...
    @abstractmethod
    async def save_analysis(
        self, job_item_id: UUID, user_id: UUID,
        category_id: int, source_url: str,
        gcs_path: str, summary: str, transcription: str,
        duration_seconds: int, size_bytes: int,
        books: list[dict],
    ) -> VideoDTO: ...


class IBookRepository(ABC):
    @abstractmethod
    async def list_for_user(self, user_id: UUID, q: str | None, page: int, page_size: int) -> list[BookDTO]: ...
    @abstractmethod
    async def get(self, book_id: UUID, user_id: UUID) -> BookDTO | None: ...
    @abstractmethod
    async def upsert(self, title: str, author: str) -> BookDTO: ...


class ICategoryRepository(ABC):
    @abstractmethod
    async def list_all(self) -> list[CategoryDTO]: ...
    @abstractmethod
    async def get_by_code(self, code: str) -> CategoryDTO | None: ...

"""Implementaciones SQLAlchemy de todos los repositorios."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.dtos import (
    AllowedUserDTO, BookDTO, CategoryDTO, JobDTO,
    JobItemDTO, UserDTO, VideoDTO,
)
from app.application.interfaces.repositories import (
    IAllowlistRepository, IBookRepository, ICategoryRepository,
    IJobRepository, IUserRepository, IVideoRepository,
)
from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.infrastructure.db.models import (
    AllowedUserModel, BookModel, CategoryModel,
    JobItemModel, JobModel, UserModel, VideoModel,
    VideoBookModel, UserBookModel,
)

log = get_logger(__name__)


# ── helpers ────────────────────────────────────────────────────────────────────

def _user_to_dto(m: UserModel) -> UserDTO:
    return UserDTO(id=m.id, email=m.email, display_name=m.display_name or "",
                   avatar_url=m.avatar_url, role=m.role)

def _allowed_to_dto(m: AllowedUserModel) -> AllowedUserDTO:
    return AllowedUserDTO(email=m.email, role=m.role, is_active=m.is_active,
                          added_at=m.added_at, added_by_email=m.added_by_email,
                          revoked_at=m.revoked_at, notes=m.notes)

def _job_to_dto(m: JobModel) -> JobDTO:
    return JobDTO(id=m.id, user_id=m.user_id, type=m.type, status=m.status,
                  total_items=m.total_items, completed_items=m.completed_items,
                  failed_items=m.failed_items, created_at=m.created_at,
                  started_at=m.started_at, completed_at=m.completed_at,
                  error_message=m.error_message)

def _item_to_dto(m: JobItemModel) -> JobItemDTO:
    return JobItemDTO(id=m.id, job_id=m.job_id, user_id=m.user_id,
                      source_url=m.source_url, status=m.status,
                      gcs_video_path=m.gcs_video_path, attempts=m.attempts,
                      error_message=m.error_message, created_at=m.created_at,
                      updated_at=m.updated_at)

def _video_to_dto(m: VideoModel) -> VideoDTO:
    return VideoDTO(id=m.id, user_id=m.user_id, job_item_id=m.job_item_id,
                    category_id=m.category_id, source_url=m.source_url,
                    gcs_video_path=m.gcs_video_path, summary=m.summary,
                    transcription=m.transcription, duration_seconds=m.duration_seconds,
                    size_bytes=m.size_bytes, created_at=m.created_at)

def _book_to_dto(m: BookModel) -> BookDTO:
    return BookDTO(id=m.id, title_normalized=m.title_normalized, title=m.title,
                   author=m.author, amazon_url=m.amazon_url, created_at=m.created_at)

def _cat_to_dto(m: CategoryModel, video_count: int = 0) -> CategoryDTO:
    return CategoryDTO(id=m.id, code=m.code, display_name=m.display_name,
                       icon_class=m.icon_class or "", sort_order=m.sort_order or 0,
                       video_count=video_count)


# ── UserRepository ─────────────────────────────────────────────────────────────

class UserRepository(IUserRepository):
    def __init__(self, session: AsyncSession):
        self._s = session

    async def get_by_email(self, email: str) -> UserDTO | None:
        r = await self._s.execute(select(UserModel).where(UserModel.email == email.lower()))
        m = r.scalar_one_or_none()
        return _user_to_dto(m) if m else None

    async def upsert_on_login(self, email: str, display_name: str,
                               avatar_url: str | None, role: str) -> UserDTO:
        email = email.lower()
        r = await self._s.execute(select(UserModel).where(UserModel.email == email))
        m = r.scalar_one_or_none()
        if m:
            m.display_name = display_name
            m.avatar_url = avatar_url
            m.updated_at = datetime.utcnow()
        else:
            m = UserModel(email=email, display_name=display_name,
                          avatar_url=avatar_url, role=role)
            self._s.add(m)
        await self._s.flush()
        await self._s.refresh(m)
        return _user_to_dto(m)


# ── AllowlistRepository ────────────────────────────────────────────────────────

class AllowlistRepository(IAllowlistRepository):
    def __init__(self, session: AsyncSession):
        self._s = session

    async def get_all_active(self) -> list[AllowedUserDTO]:
        r = await self._s.execute(
            select(AllowedUserModel).where(AllowedUserModel.is_active == True))
        return [_allowed_to_dto(m) for m in r.scalars().all()]

    async def add(self, email: str, role: str, added_by_email: str) -> AllowedUserDTO:
        email = email.lower()
        r = await self._s.execute(select(AllowedUserModel).where(AllowedUserModel.email == email))
        m = r.scalar_one_or_none()
        if m:
            if m.is_active:
                raise ConflictError(f"{email} ya está en la allowlist")
            m.is_active = True
            m.role = role
            m.added_by_email = added_by_email
            m.revoked_at = None
            m.added_at = datetime.utcnow()
        else:
            m = AllowedUserModel(email=email, role=role, added_by_email=added_by_email)
            self._s.add(m)
        await self._s.flush()
        await self._s.refresh(m)
        return _allowed_to_dto(m)

    async def deactivate(self, email: str) -> None:
        email = email.lower()
        r = await self._s.execute(select(AllowedUserModel).where(AllowedUserModel.email == email))
        m = r.scalar_one_or_none()
        if not m or not m.is_active:
            raise NotFoundError(f"{email} no está en la allowlist activa")
        m.is_active = False
        m.revoked_at = datetime.utcnow()
        await self._s.flush()

    async def list_all(self) -> list[AllowedUserDTO]:
        r = await self._s.execute(
            select(AllowedUserModel).order_by(AllowedUserModel.added_at.desc()))
        return [_allowed_to_dto(m) for m in r.scalars().all()]


# ── JobRepository ──────────────────────────────────────────────────────────────

class JobRepository(IJobRepository):
    def __init__(self, session: AsyncSession):
        self._s = session

    async def create(self, user_id: UUID, type_: str, total_items: int) -> JobDTO:
        m = JobModel(user_id=user_id, type=type_, total_items=total_items)
        self._s.add(m)
        await self._s.flush()
        await self._s.refresh(m)
        return _job_to_dto(m)

    async def get(self, job_id: UUID, user_id: UUID) -> JobDTO | None:
        r = await self._s.execute(
            select(JobModel).where(JobModel.id == job_id, JobModel.user_id == user_id))
        m = r.scalar_one_or_none()
        return _job_to_dto(m) if m else None

    async def list_for_user(self, user_id: UUID, page: int, page_size: int) -> list[JobDTO]:
        r = await self._s.execute(
            select(JobModel).where(JobModel.user_id == user_id)
            .order_by(JobModel.created_at.desc())
            .offset((page - 1) * page_size).limit(page_size))
        return [_job_to_dto(m) for m in r.scalars().all()]

    async def create_items(self, job_id: UUID, user_id: UUID, urls: list[str]) -> list[JobItemDTO]:
        items = [JobItemModel(job_id=job_id, user_id=user_id, source_url=url) for url in urls]
        self._s.add_all(items)
        await self._s.flush()
        for i in items:
            await self._s.refresh(i)
        return [_item_to_dto(i) for i in items]

    async def get_item(self, item_id: UUID) -> JobItemDTO | None:
        r = await self._s.execute(select(JobItemModel).where(JobItemModel.id == item_id))
        m = r.scalar_one_or_none()
        return _item_to_dto(m) if m else None

    async def get_items(self, job_id: UUID, user_id: UUID) -> list[JobItemDTO]:
        r = await self._s.execute(
            select(JobItemModel).where(
                JobItemModel.job_id == job_id, JobItemModel.user_id == user_id)
            .order_by(JobItemModel.created_at))
        return [_item_to_dto(m) for m in r.scalars().all()]

    async def update_item_status(self, item_id: UUID, status: str,
                                  error: str | None = None) -> None:
        await self._s.execute(
            update(JobItemModel).where(JobItemModel.id == item_id)
            .values(status=status, error_message=error, updated_at=datetime.utcnow()))

    async def increment_job_counter(self, job_id: UUID, field: str) -> None:
        if field not in {"completed_items", "failed_items"}:
            raise ValueError(f"Campo inválido: {field}")
        await self._s.execute(
            text(f"UPDATE jobs SET {field} = {field} + 1 WHERE id = :jid"),
            {"jid": str(job_id)})

    async def cancel_job(self, job_id: UUID, user_id: UUID) -> None:
        r = await self._s.execute(
            select(JobModel).where(JobModel.id == job_id, JobModel.user_id == user_id))
        m = r.scalar_one_or_none()
        if not m:
            raise NotFoundError("Job no encontrado")
        m.status = "cancelled"
        m.completed_at = datetime.utcnow()
        await self._s.flush()


# ── VideoRepository ────────────────────────────────────────────────────────────

class VideoRepository(IVideoRepository):
    def __init__(self, session: AsyncSession):
        self._s = session

    async def list_for_user(self, user_id: UUID, category_id: int | None,
                             q: str | None, page: int, page_size: int) -> list[VideoDTO]:
        stmt = select(VideoModel).where(VideoModel.user_id == user_id)
        if category_id is not None:
            stmt = stmt.where(VideoModel.category_id == category_id)
        if q:
            stmt = stmt.where(VideoModel.summary.ilike(f"%{q}%"))
        stmt = stmt.order_by(VideoModel.created_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        r = await self._s.execute(stmt)
        return [_video_to_dto(m) for m in r.scalars().all()]

    async def get(self, video_id: UUID, user_id: UUID) -> VideoDTO | None:
        r = await self._s.execute(
            select(VideoModel).where(VideoModel.id == video_id, VideoModel.user_id == user_id))
        m = r.scalar_one_or_none()
        return _video_to_dto(m) if m else None

    async def delete(self, video_id: UUID, user_id: UUID) -> str | None:
        r = await self._s.execute(
            select(VideoModel).where(VideoModel.id == video_id, VideoModel.user_id == user_id))
        m = r.scalar_one_or_none()
        if not m:
            raise NotFoundError("Video no encontrado")
        gcs_path = m.gcs_video_path
        await self._s.delete(m)
        await self._s.flush()
        return gcs_path

    async def save_analysis(self, job_item_id: UUID, user_id: UUID, category_id: int,
                             source_url: str, gcs_path: str, summary: str,
                             transcription: str, duration_seconds: int,
                             size_bytes: int, books: list[dict]) -> VideoDTO:
        video = VideoModel(user_id=user_id, job_item_id=job_item_id, category_id=category_id,
                           source_url=source_url, gcs_video_path=gcs_path, summary=summary,
                           transcription=transcription, duration_seconds=duration_seconds,
                           size_bytes=size_bytes)
        self._s.add(video)
        await self._s.flush()
        await self._s.refresh(video)
        for book_data in books:
            title = (book_data.get("titulo") or book_data.get("title") or "").strip()
            author = (book_data.get("autor") or book_data.get("author") or "").strip()
            if not title:
                continue
            title_norm = title.lower()
            r = await self._s.execute(
                select(BookModel).where(BookModel.title_normalized == title_norm))
            book_m = r.scalar_one_or_none()
            if not book_m:
                book_m = BookModel(title_normalized=title_norm, title=title, author=author)
                self._s.add(book_m)
                await self._s.flush()
                await self._s.refresh(book_m)
            self._s.add(VideoBookModel(video_id=video.id, book_id=book_m.id))
            ub_r = await self._s.execute(
                select(UserBookModel).where(UserBookModel.user_id == user_id,
                                             UserBookModel.book_id == book_m.id))
            if not ub_r.scalar_one_or_none():
                self._s.add(UserBookModel(user_id=user_id, book_id=book_m.id))
        await self._s.flush()
        return _video_to_dto(video)


# ── BookRepository ─────────────────────────────────────────────────────────────

class BookRepository(IBookRepository):
    def __init__(self, session: AsyncSession):
        self._s = session

    async def list_for_user(self, user_id: UUID, q: str | None,
                             page: int, page_size: int) -> list[BookDTO]:
        stmt = (select(BookModel)
                .join(UserBookModel, UserBookModel.book_id == BookModel.id)
                .where(UserBookModel.user_id == user_id))
        if q:
            stmt = stmt.where(BookModel.title.ilike(f"%{q}%"))
        stmt = stmt.order_by(UserBookModel.first_found_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        r = await self._s.execute(stmt)
        return [_book_to_dto(m) for m in r.scalars().all()]

    async def get(self, book_id: UUID, user_id: UUID) -> BookDTO | None:
        r = await self._s.execute(
            select(BookModel)
            .join(UserBookModel, UserBookModel.book_id == BookModel.id)
            .where(BookModel.id == book_id, UserBookModel.user_id == user_id))
        m = r.scalar_one_or_none()
        return _book_to_dto(m) if m else None

    async def upsert(self, title: str, author: str) -> BookDTO:
        title_norm = title.lower().strip()
        r = await self._s.execute(select(BookModel).where(BookModel.title_normalized == title_norm))
        m = r.scalar_one_or_none()
        if not m:
            m = BookModel(title_normalized=title_norm, title=title, author=author)
            self._s.add(m)
            await self._s.flush()
            await self._s.refresh(m)
        return _book_to_dto(m)


# ── CategoryRepository ─────────────────────────────────────────────────────────

class CategoryRepository(ICategoryRepository):
    def __init__(self, session: AsyncSession):
        self._s = session

    async def list_all(self) -> list[CategoryDTO]:
        r = await self._s.execute(
            select(CategoryModel).order_by(CategoryModel.sort_order))
        return [_cat_to_dto(m) for m in r.scalars().all()]

    async def get_by_code(self, code: str) -> CategoryDTO | None:
        r = await self._s.execute(
            select(CategoryModel).where(CategoryModel.code == code))
        m = r.scalar_one_or_none()
        return _cat_to_dto(m) if m else None

"""Todos los routers FastAPI de la aplicación."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.dtos import (
    AllowedUserDTO, BookDTO, CategoryDTO, JobDTO, UserDTO, VideoDTO,
)
from app.application.use_cases.manage_allowlist import ManageAllowlist
from app.application.use_cases.process_urls import ProcessBatchUrls, ProcessSingleUrl
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.infrastructure.auth import get_current_user, require_admin
from app.infrastructure.cloud_tasks import CloudTasksDispatcher
from app.infrastructure.db.database import get_session
from app.infrastructure.db.repositories import (
    AllowlistRepository, BookRepository, CategoryRepository,
    JobRepository, VideoRepository,
)
from app.infrastructure.gcs import GCSStorageClient

# ── Health ─────────────────────────────────────────────────────────────────────

health_router = APIRouter(tags=["health"])


@health_router.get("/health")
async def health():
    return {"status": "ok"}


@health_router.get("/")
async def root():
    return {"status": "ok"}



# ── Auth ───────────────────────────────────────────────────────────────────────

auth_router = APIRouter(prefix="/auth", tags=["auth"])


@auth_router.get("/me")
async def me(current_user: UserDTO = Depends(get_current_user)):
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "display_name": current_user.display_name,
        "avatar_url": current_user.avatar_url,
        "role": current_user.role,
    }


# ── Videos ────────────────────────────────────────────────────────────────────

videos_router = APIRouter(prefix="/videos", tags=["videos"])


def _video_response(v: VideoDTO) -> dict:
    return {
        "id": str(v.id),
        "source_url": v.source_url,
        "category_id": v.category_id,
        "summary": v.summary,
        "duration_seconds": v.duration_seconds,
        "size_bytes": v.size_bytes,
        "created_at": v.created_at.isoformat(),
        "signed_url": v.signed_url,
    }


@videos_router.get("")
async def list_videos(
    category_id: int | None = Query(None),
    q: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = VideoRepository(session)
    storage = GCSStorageClient()
    videos = await repo.list_for_user(current_user.id, category_id, q, page, page_size)
    result = []
    for v in videos:
        try:
            signed_url = await storage.generate_signed_url(v.gcs_video_path)
            v.signed_url = signed_url
        except Exception:
            v.signed_url = None
        result.append(_video_response(v))
    return result


@videos_router.get("/{video_id}")
async def get_video(
    video_id: UUID,
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = VideoRepository(session)
    storage = GCSStorageClient()
    v = await repo.get(video_id, current_user.id)
    if not v:
        raise HTTPException(status_code=404, detail="Video no encontrado")
    try:
        v.signed_url = await storage.generate_signed_url(v.gcs_video_path)
    except Exception:
        v.signed_url = None
    return _video_response(v)


@videos_router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video(
    video_id: UUID,
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = VideoRepository(session)
    storage = GCSStorageClient()
    try:
        gcs_path = await repo.delete(video_id, current_user.id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    if gcs_path:
        await storage.delete_object(gcs_path)


# ── Books ─────────────────────────────────────────────────────────────────────

books_router = APIRouter(prefix="/books", tags=["books"])


def _book_response(b: BookDTO) -> dict:
    return {
        "id": str(b.id),
        "title": b.title,
        "author": b.author,
        "amazon_url": b.amazon_url,
        "created_at": b.created_at.isoformat(),
    }


@books_router.get("")
async def list_books(
    q: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = BookRepository(session)
    books = await repo.list_for_user(current_user.id, q, page, page_size)
    return [_book_response(b) for b in books]


@books_router.get("/{book_id}")
async def get_book(
    book_id: UUID,
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = BookRepository(session)
    b = await repo.get(book_id, current_user.id)
    if not b:
        raise HTTPException(status_code=404, detail="Libro no encontrado")
    return _book_response(b)


# ── Categories ────────────────────────────────────────────────────────────────

categories_router = APIRouter(prefix="/categories", tags=["categories"])


@categories_router.get("")
async def list_categories(
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = CategoryRepository(session)
    cats = await repo.list_all()
    return [
        {
            "id": c.id,
            "code": c.code,
            "display_name": c.display_name,
            "icon_class": c.icon_class,
            "sort_order": c.sort_order,
        }
        for c in cats
    ]


# ── Process ───────────────────────────────────────────────────────────────────

process_router = APIRouter(prefix="/process", tags=["process"])


class SingleUrlRequest(BaseModel):
    url: str


@process_router.post("/single", status_code=status.HTTP_202_ACCEPTED)
async def process_single(
    body: SingleUrlRequest,
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    job_repo = JobRepository(session)
    dispatcher = CloudTasksDispatcher()
    use_case = ProcessSingleUrl(job_repo, dispatcher)
    try:
        job = await use_case.execute(current_user.id, body.url)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"job_id": str(job.id), "status": job.status, "total_items": job.total_items}


@process_router.post("/batch", status_code=status.HTTP_202_ACCEPTED)
async def process_batch(
    file: UploadFile = File(...),
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    content_bytes = await file.read()
    try:
        raw_content = content_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="El archivo debe ser texto UTF-8")
    job_repo = JobRepository(session)
    dispatcher = CloudTasksDispatcher()
    use_case = ProcessBatchUrls(job_repo, dispatcher)
    try:
        job = await use_case.execute(current_user.id, raw_content)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"job_id": str(job.id), "status": job.status, "total_items": job.total_items}


# ── Jobs ──────────────────────────────────────────────────────────────────────

jobs_router = APIRouter(prefix="/jobs", tags=["jobs"])


def _job_response(j: JobDTO) -> dict:
    return {
        "id": str(j.id),
        "type": j.type,
        "status": j.status,
        "total_items": j.total_items,
        "completed_items": j.completed_items,
        "failed_items": j.failed_items,
        "created_at": j.created_at.isoformat(),
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
    }


@jobs_router.get("")
async def list_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = JobRepository(session)
    jobs = await repo.list_for_user(current_user.id, page, page_size)
    return [_job_response(j) for j in jobs]


@jobs_router.get("/{job_id}")
async def get_job(
    job_id: UUID,
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = JobRepository(session)
    j = await repo.get(job_id, current_user.id)
    if not j:
        raise HTTPException(status_code=404, detail="Job no encontrado")
    return _job_response(j)


@jobs_router.get("/{job_id}/items")
async def get_job_items(
    job_id: UUID,
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = JobRepository(session)
    j = await repo.get(job_id, current_user.id)
    if not j:
        raise HTTPException(status_code=404, detail="Job no encontrado")
    items = await repo.get_items(job_id, current_user.id)
    return [
        {
            "id": str(i.id),
            "source_url": i.source_url,
            "status": i.status,
            "attempts": i.attempts,
            "error_message": i.error_message,
            "created_at": i.created_at.isoformat(),
            "updated_at": i.updated_at.isoformat(),
        }
        for i in items
    ]


@jobs_router.post("/{job_id}/cancel", status_code=status.HTTP_200_OK)
async def cancel_job(
    job_id: UUID,
    current_user: UserDTO = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    repo = JobRepository(session)
    try:
        await repo.cancel_job(job_id, current_user.id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"detail": "Job cancelado"}


# ── Admin ─────────────────────────────────────────────────────────────────────

admin_router = APIRouter(prefix="/admin", tags=["admin"])


class AddAllowlistRequest(BaseModel):
    email: str
    role: str = "user"


@admin_router.get("/allowlist")
async def list_allowlist(
    admin: UserDTO = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    repo = AllowlistRepository(session)
    uc = ManageAllowlist(repo)
    entries = await uc.list_all()
    return [
        {
            "email": e.email,
            "role": e.role,
            "is_active": e.is_active,
            "added_at": e.added_at.isoformat(),
            "added_by_email": e.added_by_email,
            "revoked_at": e.revoked_at.isoformat() if e.revoked_at else None,
        }
        for e in entries
    ]


@admin_router.post("/allowlist", status_code=status.HTTP_201_CREATED)
async def add_to_allowlist(
    body: AddAllowlistRequest,
    admin: UserDTO = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    repo = AllowlistRepository(session)
    uc = ManageAllowlist(repo)
    try:
        entry = await uc.add(body.email, body.role, admin.email)
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"email": entry.email, "role": entry.role, "is_active": entry.is_active}


@admin_router.delete("/allowlist/{email}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_allowlist(
    email: str,
    admin: UserDTO = Depends(require_admin),
    session: AsyncSession = Depends(get_session),
):
    repo = AllowlistRepository(session)
    uc = ManageAllowlist(repo)
    try:
        await uc.deactivate(email, admin.email)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

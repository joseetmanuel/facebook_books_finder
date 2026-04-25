"""Handler principal del worker: orquesta el pipeline completo."""
from __future__ import annotations

import traceback
import uuid
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.interfaces.ai import IGeminiClient
from app.application.interfaces.storage import IStorageClient
from app.core.exceptions import DownloadError, GeminiError, StorageError, ValidationFileError
from app.core.logging import get_logger
from app.infrastructure.db.models import AlertsPendingModel, FailedTaskModel, JobItemModel
from app.infrastructure.db.repositories import CategoryRepository, JobRepository, VideoRepository
from worker.pipeline.downloader import cleanup, download_video
from worker.pipeline.validator import validate_video

log = get_logger(__name__)

MAX_ATTEMPTS = 3
GCS_PATH_TEMPLATE = "users/{user_id}/videos/{job_item_id}.mp4"


@dataclass
class ProcessRequest:
    job_item_id: UUID


async def handle_process(
    req: ProcessRequest,
    session: AsyncSession,
    storage: IStorageClient,
    gemini: IGeminiClient,
) -> dict:
    """Punto de entrada del handler. Nunca lanza excepción — errores se persisten."""
    job_item_id = req.job_item_id
    structlog.contextvars.bind_contextvars(job_item_id=str(job_item_id))

    # ── 1. SELECT FOR UPDATE (idempotencia) ───────────────────────────────────
    async with session.begin():
        result = await session.execute(
            select(JobItemModel)
            .where(JobItemModel.id == job_item_id)
            .with_for_update(skip_locked=False)
        )
        item: JobItemModel | None = result.scalar_one_or_none()

        if item is None:
            log.warning("process_item_not_found")
            return {"status": "skipped", "reason": "not_found"}
        if item.status == "completed":
            log.info("process_already_completed")
            return {"status": "skipped", "reason": "already_completed"}
        if item.status == "failed":
            log.info("process_already_failed")
            return {"status": "skipped", "reason": "already_failed"}

        item.attempts += 1
        item.status = "processing"
        structlog.contextvars.bind_contextvars(
            user_id=str(item.user_id), job_id=str(item.job_id),
            attempts=item.attempts, source_url=item.source_url,
        )
        log.info("process_start")

    # ── 2. Pipeline ───────────────────────────────────────────────────────────
    local_path: Path | None = None
    gcs_path: str | None = None

    try:
        local_path = await download_video(item.source_url, str(job_item_id))

        gcs_destination = GCS_PATH_TEMPLATE.format(
            user_id=str(item.user_id), job_item_id=str(job_item_id)
        )
        gcs_path = await storage.upload_file(str(local_path), gcs_destination)
        log.info("process_gcs_uploaded", gcs_path=gcs_path)

        video_meta = await validate_video(local_path)

        async with session.begin():
            await session.execute(
                text("UPDATE job_items SET gcs_video_path=:p WHERE id=:id"),
                {"p": gcs_path, "id": str(job_item_id)},
            )

        analysis = await gemini.analyze_video(str(local_path), video_meta.size_bytes)
        log.info("process_gemini_ok", category=analysis.category, books_found=len(analysis.books))

        async with session.begin():
            cat_repo = CategoryRepository(session)
            cat = await cat_repo.get_by_code(analysis.category) or await cat_repo.get_by_code("general")
            video_repo = VideoRepository(session)
            await video_repo.save_analysis(
                job_item_id=job_item_id, user_id=item.user_id,
                category_id=cat.id, source_url=item.source_url,
                gcs_path=gcs_path, summary=analysis.summary,
                transcription="", duration_seconds=video_meta.duration_seconds,
                size_bytes=video_meta.size_bytes, books=analysis.books,
            )
            await session.execute(
                text("UPDATE job_items SET status='completed', updated_at=NOW() WHERE id=:id"),
                {"id": str(job_item_id)},
            )
            job_repo = JobRepository(session)
            await job_repo.increment_job_counter(item.job_id, "completed_items")
            await _maybe_close_job(session, item.job_id)

        log.info("process_completed")
        return {"status": "ok"}

    except (DownloadError, ValidationFileError, GeminiError, StorageError) as e:
        error_detail = f"{type(e).__name__}: {e}\n{traceback.format_exc()}"
        log.error("process_pipeline_error", error_type=type(e).__name__, detail=str(e))
        await _handle_failure(session, item, error_detail, gcs_path, storage)
        return {"status": "failed", "error": str(e)}

    except Exception as e:
        error_detail = f"Unexpected: {type(e).__name__}: {e}\n{traceback.format_exc()}"
        log.exception("process_unexpected_error")
        await _handle_failure(session, item, error_detail, gcs_path, storage)
        return {"status": "failed", "error": str(e)}

    finally:
        if local_path:
            cleanup(local_path)


async def _handle_failure(
    session: AsyncSession, item: JobItemModel,
    error_detail: str, gcs_path: str | None, storage: IStorageClient,
) -> None:
    is_dead_letter = item.attempts >= MAX_ATTEMPTS
    async with session.begin():
        session.add(AlertsPendingModel(
            id=uuid.uuid4(), job_item_id=item.id, source_url=item.source_url,
            user_id=item.user_id, error_detail=error_detail[:4000],
        ))
        if is_dead_letter:
            session.add(FailedTaskModel(
                id=uuid.uuid4(), job_item_id=item.id,
                payload=f'{{"source_url": "{item.source_url}"}}',
                error=error_detail[:4000],
            ))
            await session.execute(
                text("UPDATE job_items SET status='failed', error_message=:err, updated_at=NOW() WHERE id=:id"),
                {"err": error_detail[:500], "id": str(item.id)},
            )
            job_repo = JobRepository(session)
            await job_repo.increment_job_counter(item.job_id, "failed_items")
            await _maybe_close_job(session, item.job_id)
            log.error("process_dead_letter", job_item_id=str(item.id), attempts=item.attempts)
        else:
            await session.execute(
                text("UPDATE job_items SET status='pending', error_message=:err, updated_at=NOW() WHERE id=:id"),
                {"err": error_detail[:500], "id": str(item.id)},
            )
    if is_dead_letter and gcs_path:
        try:
            await storage.delete_object(gcs_path)
        except Exception:
            pass


async def _maybe_close_job(session: AsyncSession, job_id: UUID) -> None:
    result = await session.execute(
        text("SELECT total_items, completed_items, failed_items FROM jobs WHERE id=:jid"),
        {"jid": str(job_id)},
    )
    row = result.mappings().one_or_none()
    if row and (row["completed_items"] + row["failed_items"]) >= row["total_items"]:
        new_status = "completed" if row["failed_items"] == 0 else "failed"
        await session.execute(
            text("UPDATE jobs SET status=:s, completed_at=NOW() WHERE id=:jid"),
            {"s": new_status, "jid": str(job_id)},
        )
        log.info("job_closed", job_id=str(job_id), status=new_status)

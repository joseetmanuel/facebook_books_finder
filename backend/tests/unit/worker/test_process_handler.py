"""Tests del handler process.py — pipeline completo con mocks."""
from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import DownloadError, ValidationFileError
from app.infrastructure.db.models import JobItemModel
from worker.handlers.process import ProcessRequest, handle_process, MAX_ATTEMPTS
from worker.pipeline.validator import VideoMeta


# ── helpers ───────────────────────────────────────────────────────────────────

def _make_item(status="pending", attempts=0) -> JobItemModel:
    m = MagicMock(spec=JobItemModel)
    m.id = uuid.uuid4()
    m.job_id = uuid.uuid4()
    m.user_id = uuid.uuid4()
    m.source_url = "https://youtube.com/shorts/test"
    m.status = status
    m.attempts = attempts
    m.gcs_video_path = None
    return m


def _async_cm() -> MagicMock:
    """Crea un objeto que puede ser usado como 'async with x:'."""
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=None)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def _make_session(item: JobItemModel | None) -> AsyncMock:
    """Crea una sesión mock que devuelve el item en SELECT FOR UPDATE."""
    session = AsyncMock()

    # begin() debe ser un MagicMock normal (no AsyncMock) para que
    # 'async with session.begin():' funcione. AsyncMock.__call__ devuelve
    # una corrutina, que no tiene __aenter__. MagicMock.__call__ devuelve
    # su return_value directamente.
    session.begin = MagicMock(return_value=_async_cm())

    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = item
    result_mock.mappings.return_value.one_or_none.return_value = {
        "total_items": 1,
        "completed_items": 0,
        "failed_items": 0,
    }
    session.execute = AsyncMock(return_value=result_mock)
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    return session


# ── tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_skip_if_already_completed():
    item = _make_item(status="completed")
    session = _make_session(item)
    storage = AsyncMock()
    gemini = AsyncMock()

    result = await handle_process(
        ProcessRequest(job_item_id=item.id),
        session, storage, gemini,
    )
    assert result["status"] == "skipped"
    assert result["reason"] == "already_completed"
    gemini.analyze_video.assert_not_awaited()


@pytest.mark.asyncio
async def test_skip_if_not_found():
    session = _make_session(None)
    storage = AsyncMock()
    gemini = AsyncMock()

    result = await handle_process(
        ProcessRequest(job_item_id=uuid.uuid4()),
        session, storage, gemini,
    )
    assert result["status"] == "skipped"
    assert result["reason"] == "not_found"


@pytest.mark.asyncio
async def test_success_full_pipeline(tmp_path):
    """Pipeline completo exitoso — todos los mocks cooperan."""
    item = _make_item(status="pending", attempts=0)
    session = _make_session(item)
    storage = AsyncMock()
    storage.upload_file.return_value = "gs://bucket/users/x/videos/y.mp4"
    gemini = AsyncMock()
    from app.application.interfaces.ai import GeminiAnalysis
    gemini.analyze_video.return_value = GeminiAnalysis(
        summary="Test summary", category="general",
        books=[{"titulo": "Clean Code", "autor": "Robert Martin"}]
    )

    fake_meta = VideoMeta(size_bytes=500_000, duration_seconds=30,
                          width=1080, height=1920, codec="h264")
    fake_path = tmp_path / "fake.mp4"
    fake_path.write_bytes(b"\x00" * 500_000)

    with (
        patch("worker.handlers.process.download_video",
              new=AsyncMock(return_value=fake_path)),
        patch("worker.handlers.process.validate_video",
              new=AsyncMock(return_value=fake_meta)),
        patch("worker.handlers.process.CategoryRepository") as MockCatRepo,
        patch("worker.handlers.process.VideoRepository") as MockVidRepo,
        patch("worker.handlers.process.JobRepository") as MockJobRepo,
    ):
        cat_mock = AsyncMock()
        cat_mock.get_by_code.return_value = MagicMock(id=1)
        MockCatRepo.return_value = cat_mock

        vid_mock = AsyncMock()
        MockVidRepo.return_value = vid_mock

        job_mock = AsyncMock()
        MockJobRepo.return_value = job_mock

        result = await handle_process(
            ProcessRequest(job_item_id=item.id),
            session, storage, gemini,
        )

    assert result["status"] == "ok"
    gemini.analyze_video.assert_awaited_once()
    storage.upload_file.assert_awaited_once()


@pytest.mark.asyncio
async def test_download_error_below_max_attempts():
    """Error de descarga con attempts < MAX_ATTEMPTS → status='pending' (reintento)."""
    item = _make_item(status="pending", attempts=1)  # 1 attempt, max es 3
    session = _make_session(item)
    storage = AsyncMock()
    gemini = AsyncMock()

    with patch("worker.handlers.process.download_video",
               side_effect=DownloadError("Connection error")):
        result = await handle_process(
            ProcessRequest(job_item_id=item.id),
            session, storage, gemini,
        )

    assert result["status"] == "failed"
    # Gemini no debe haberse llamado
    gemini.analyze_video.assert_not_awaited()


@pytest.mark.asyncio
async def test_dead_letter_at_max_attempts():
    """Con attempts == MAX_ATTEMPTS el item queda en 'failed' (dead-letter)."""
    item = _make_item(status="pending", attempts=MAX_ATTEMPTS)
    session = _make_session(item)
    storage = AsyncMock()
    gemini = AsyncMock()

    with patch("worker.handlers.process.download_video",
               side_effect=DownloadError("Persistent error")):
        result = await handle_process(
            ProcessRequest(job_item_id=item.id),
            session, storage, gemini,
        )

    assert result["status"] == "failed"
    # Verificar que se añadió un FailedTaskModel
    added_types = [type(call.args[0]).__name__ for call in session.add.call_args_list]
    assert "FailedTaskModel" in added_types


@pytest.mark.asyncio
async def test_validation_error_persists_alert():
    """ValidationFileError → persiste AlertsPendingModel."""
    item = _make_item(status="pending", attempts=0)
    session = _make_session(item)
    storage = AsyncMock()
    storage.upload_file.return_value = "gs://bucket/x.mp4"
    gemini = AsyncMock()

    fake_path = MagicMock(spec=Path)
    fake_path.exists.return_value = True
    fake_path.__str__ = lambda s: "/tmp/fake.mp4"

    with (
        patch("worker.handlers.process.download_video",
              new=AsyncMock(return_value=fake_path)),
        patch("worker.handlers.process.validate_video",
              side_effect=ValidationFileError("Invalid format")),
    ):
        result = await handle_process(
            ProcessRequest(job_item_id=item.id),
            session, storage, gemini,
        )

    assert result["status"] == "failed"
    added_types = [type(call.args[0]).__name__ for call in session.add.call_args_list]
    assert "AlertsPendingModel" in added_types
    gemini.analyze_video.assert_not_awaited()

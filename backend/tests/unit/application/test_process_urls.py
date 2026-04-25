"""Tests unitarios de ProcessSingleUrl y ProcessBatchUrls."""
from __future__ import annotations

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, call
from uuid import uuid4

from app.application.dtos import JobDTO, JobItemDTO
from app.application.use_cases.process_urls import ProcessSingleUrl, ProcessBatchUrls
from app.core.exceptions import ValidationError


def _make_job(**kwargs) -> JobDTO:
    defaults = dict(
        id=uuid4(), user_id=uuid4(), type="single", status="pending",
        total_items=1, completed_items=0, failed_items=0,
        created_at=datetime.utcnow(),
    )
    defaults.update(kwargs)
    return JobDTO(**defaults)


def _make_item(job_id=None, url="https://youtube.com/shorts/abc") -> JobItemDTO:
    return JobItemDTO(
        id=uuid4(), job_id=job_id or uuid4(), user_id=uuid4(),
        source_url=url, status="pending", gcs_video_path=None,
        attempts=0, error_message=None,
        created_at=datetime.utcnow(), updated_at=datetime.utcnow(),
    )


@pytest.fixture
def mock_job_repo():
    repo = AsyncMock()
    job = _make_job()
    repo.create.return_value = job
    repo.create_items.return_value = [_make_item(job_id=job.id)]
    return repo


@pytest.fixture
def mock_dispatcher():
    return AsyncMock()


# ── ProcessSingleUrl ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_single_url_valid_youtube(mock_job_repo, mock_dispatcher):
    uc = ProcessSingleUrl(mock_job_repo, mock_dispatcher)
    user_id = uuid4()
    job = await uc.execute(user_id, "https://youtube.com/shorts/test123")
    mock_job_repo.create.assert_awaited_once()
    mock_dispatcher.ensure_queue.assert_awaited_once()
    mock_dispatcher.enqueue.assert_awaited_once()
    assert job.type == "single"


@pytest.mark.asyncio
async def test_single_url_valid_facebook(mock_job_repo, mock_dispatcher):
    uc = ProcessSingleUrl(mock_job_repo, mock_dispatcher)
    await uc.execute(uuid4(), "https://www.facebook.com/reel/1234567890")
    mock_job_repo.create.assert_awaited_once()


@pytest.mark.asyncio
async def test_single_url_invalid_domain_raises(mock_job_repo, mock_dispatcher):
    uc = ProcessSingleUrl(mock_job_repo, mock_dispatcher)
    with pytest.raises(ValidationError, match="Dominio no permitido"):
        await uc.execute(uuid4(), "https://malicious.com/video")
    mock_job_repo.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_single_url_no_scheme_raises(mock_job_repo, mock_dispatcher):
    uc = ProcessSingleUrl(mock_job_repo, mock_dispatcher)
    with pytest.raises(ValidationError, match="URL inválida"):
        await uc.execute(uuid4(), "youtube.com/shorts/test")


# ── ProcessBatchUrls ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_batch_valid_urls(mock_job_repo, mock_dispatcher):
    urls = "\n".join([
        "https://youtube.com/shorts/a",
        "https://facebook.com/reel/b",
        "https://tiktok.com/@user/video/c",
    ])
    mock_job_repo.create.return_value = _make_job(type="batch", total_items=3)
    mock_job_repo.create_items.return_value = [_make_item() for _ in range(3)]

    uc = ProcessBatchUrls(mock_job_repo, mock_dispatcher)
    await uc.execute(uuid4(), urls)
    assert mock_dispatcher.enqueue.await_count == 3


@pytest.mark.asyncio
async def test_batch_empty_raises(mock_job_repo, mock_dispatcher):
    uc = ProcessBatchUrls(mock_job_repo, mock_dispatcher)
    with pytest.raises(ValidationError, match="no contiene URLs"):
        await uc.execute(uuid4(), "   \n  \n  ")


@pytest.mark.asyncio
async def test_batch_too_many_raises(mock_job_repo, mock_dispatcher):
    urls = "\n".join([f"https://youtube.com/shorts/{i}" for i in range(201)])
    uc = ProcessBatchUrls(mock_job_repo, mock_dispatcher)
    with pytest.raises(ValidationError, match="Máximo 200"):
        await uc.execute(uuid4(), urls)


@pytest.mark.asyncio
async def test_batch_ignores_blank_lines(mock_job_repo, mock_dispatcher):
    content = "\nhttps://youtube.com/shorts/a\n\nhttps://youtube.com/shorts/b\n"
    mock_job_repo.create.return_value = _make_job(type="batch", total_items=2)
    mock_job_repo.create_items.return_value = [_make_item(), _make_item()]
    uc = ProcessBatchUrls(mock_job_repo, mock_dispatcher)
    await uc.execute(uuid4(), content)
    # Solo debe crear con 2 items (ignora líneas vacías)
    assert mock_job_repo.create.await_count == 1
    _, kwargs = mock_job_repo.create.call_args
    assert kwargs["total_items"] == 2
    assert kwargs["type_"] == "batch"

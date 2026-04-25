"""Tests del validador de video (sin ffprobe real — mockeado)."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import ValidationFileError
from worker.pipeline.validator import validate_video, VideoMeta

# ── fixtures ──────────────────────────────────────────────────────────────────

VALID_FFPROBE_OUTPUT = json.dumps({
    "streams": [
        {
            "codec_type": "video",
            "codec_name": "h264",
            "width": 1920,
            "height": 1080,
            "duration": "45.3",
        }
    ],
    "format": {
        "duration": "45.3",
        "size": "10485760",
    },
})


def _make_tempfile(size_bytes: int) -> Path:
    """Crea un archivo temporal con el tamaño indicado."""
    f = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    f.write(b"\x00" * size_bytes)
    f.close()
    return Path(f.name)


@pytest.fixture(autouse=True)
def mock_ffprobe(monkeypatch):
    """Parchea _ffprobe para devolver un resultado válido por defecto."""
    async def fake_ffprobe(path):
        return json.loads(VALID_FFPROBE_OUTPUT)
    monkeypatch.setattr("worker.pipeline.validator._ffprobe", fake_ffprobe)


# ── tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_valid_video():
    path = _make_tempfile(200 * 1024)   # 200 KB
    try:
        meta = await validate_video(path)
        assert meta.duration_seconds == 45
        assert meta.size_bytes == 200 * 1024
        assert meta.codec == "h264"
    finally:
        path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_file_too_small():
    path = _make_tempfile(50 * 1024)    # 50 KB — por debajo del mínimo
    try:
        with pytest.raises(ValidationFileError, match="pequeño"):
            await validate_video(path)
    finally:
        path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_file_not_found():
    with pytest.raises(ValidationFileError, match="no encontrado"):
        await validate_video(Path("/tmp/nonexistent_file_xyz.mp4"))


@pytest.mark.asyncio
async def test_no_video_stream(monkeypatch):
    async def fake_ffprobe(path):
        return {"streams": [{"codec_type": "audio"}], "format": {"duration": "10"}}
    monkeypatch.setattr("worker.pipeline.validator._ffprobe", fake_ffprobe)

    path = _make_tempfile(200 * 1024)
    try:
        with pytest.raises(ValidationFileError, match="streams de video"):
            await validate_video(path)
    finally:
        path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_zero_duration(monkeypatch):
    async def fake_ffprobe(path):
        return {
            "streams": [{"codec_type": "video", "codec_name": "h264",
                          "width": 720, "height": 1280, "duration": "0"}],
            "format": {"duration": "0"},
        }
    monkeypatch.setattr("worker.pipeline.validator._ffprobe", fake_ffprobe)

    path = _make_tempfile(200 * 1024)
    try:
        with pytest.raises(ValidationFileError, match="Duración inválida"):
            await validate_video(path)
    finally:
        path.unlink(missing_ok=True)

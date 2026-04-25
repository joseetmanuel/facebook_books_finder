"""Tests del downloader (yt-dlp mockeado)."""
from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.core.exceptions import DownloadError
from worker.pipeline.downloader import download_video, _validate_domain


# ── domain validation ─────────────────────────────────────────────────────────

def test_validate_domain_allowed():
    _validate_domain("https://youtube.com/shorts/abc")
    _validate_domain("https://www.facebook.com/reel/123")
    _validate_domain("https://tiktok.com/@user/video/456")
    _validate_domain("https://youtu.be/dQw4w9WgXcQ")


def test_validate_domain_blocked():
    with pytest.raises(DownloadError, match="Dominio no permitido"):
        _validate_domain("https://malicious.com/video")

    with pytest.raises(DownloadError, match="Dominio no permitido"):
        _validate_domain("https://notfacebook.evil.com/video")


# ── download_video ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_download_success(tmp_path, monkeypatch):
    """yt-dlp se llama y crea el archivo correctamente."""
    output_file = tmp_path / "test-item-id.mp4"

    def fake_do_download(url, output_path):
        Path(output_path).write_bytes(b"\x00" * 200_000)

    monkeypatch.setattr("worker.pipeline.downloader._do_download", fake_do_download)
    monkeypatch.setattr(
        "worker.pipeline.downloader._DOWNLOAD_DIR", tmp_path
    )

    result = await download_video("https://youtube.com/shorts/test", "test-item-id")
    assert result.exists()
    assert result.stat().st_size == 200_000


@pytest.mark.asyncio
async def test_download_blocked_domain():
    with pytest.raises(DownloadError, match="Dominio no permitido"):
        await download_video("https://badsite.xyz/video", "some-id")


@pytest.mark.asyncio
async def test_download_empty_file(tmp_path, monkeypatch):
    """Si yt-dlp crea un archivo vacío debe lanzar DownloadError."""
    def fake_do_download(url, output_path):
        Path(output_path).write_bytes(b"")  # archivo vacío

    monkeypatch.setattr("worker.pipeline.downloader._do_download", fake_do_download)
    monkeypatch.setattr("worker.pipeline.downloader._DOWNLOAD_DIR", tmp_path)

    with pytest.raises(DownloadError, match="vacío"):
        await download_video("https://youtube.com/shorts/test", "empty-id")


@pytest.mark.asyncio
async def test_download_ytdlp_exception(tmp_path, monkeypatch):
    """Si _do_download lanza excepción, se envuelve en DownloadError."""
    def fake_do_download(url, output_path):
        raise RuntimeError("Network error")

    monkeypatch.setattr("worker.pipeline.downloader._do_download", fake_do_download)
    monkeypatch.setattr("worker.pipeline.downloader._DOWNLOAD_DIR", tmp_path)

    with pytest.raises(DownloadError, match="yt-dlp falló"):
        await download_video("https://youtube.com/shorts/test", "err-id")

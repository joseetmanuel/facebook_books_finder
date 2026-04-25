"""Wrapper async sobre yt-dlp."""
from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path

import yt_dlp

from app.core.config import get_settings
from app.core.exceptions import DownloadError
from app.core.logging import get_logger

log = get_logger(__name__)

_DOWNLOAD_DIR = Path(os.getenv("DOWNLOAD_DIR", "/tmp/downloads"))


def _validate_domain(url: str) -> None:
    settings = get_settings()
    domain = re.sub(r"^https?://(?:www\.)?", "", url).split("/")[0].lower()
    if not any(domain.endswith(d) for d in settings.allowed_domains):
        raise DownloadError(f"Dominio no permitido: {domain}")


def _ydl_opts(output_path: str) -> dict:
    return {
        "outtmpl": output_path,
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "max_filesize": 500 * 1024 * 1024,
        "socket_timeout": 60,
        "retries": 2,
        "fragment_retries": 2,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        },
    }


async def download_video(url: str, job_item_id: str) -> Path:
    """Descarga la URL y devuelve el Path del archivo .mp4."""
    _validate_domain(url)
    _DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    output_path = str(_DOWNLOAD_DIR / f"{job_item_id}.mp4")
    log.info("download_start", url=url, job_item_id=job_item_id)
    loop = asyncio.get_event_loop()
    try:
        await loop.run_in_executor(None, _do_download, url, output_path)
    except DownloadError:
        raise
    except Exception as e:
        raise DownloadError(f"yt-dlp falló para {url}: {e}") from e
    path = Path(output_path)
    if not path.exists() or path.stat().st_size == 0:
        raise DownloadError(f"Archivo vacío o no creado: {output_path}")
    log.info("download_ok", job_item_id=job_item_id, size_bytes=path.stat().st_size)
    return path


def _do_download(url: str, output_path: str) -> None:
    opts = _ydl_opts(output_path)
    with yt_dlp.YoutubeDL(opts) as ydl:
        ret = ydl.download([url])
    if ret != 0:
        raise DownloadError(f"yt-dlp retornó código {ret} para {url}")


def cleanup(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except Exception as e:
        log.warning("download_cleanup_failed", path=str(path), error=str(e))

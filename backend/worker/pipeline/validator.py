"""Validación post-download del archivo de video."""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path

from app.core.exceptions import ValidationFileError
from app.core.logging import get_logger

log = get_logger(__name__)

_MIN_SIZE_BYTES = 100 * 1024
_MAX_DURATION_HOURS = 4


@dataclass
class VideoMeta:
    size_bytes: int
    duration_seconds: int
    width: int
    height: int
    codec: str


async def validate_video(path: Path) -> VideoMeta:
    if not path.exists():
        raise ValidationFileError(f"Archivo no encontrado: {path}")

    size_bytes = path.stat().st_size
    if size_bytes < _MIN_SIZE_BYTES:
        raise ValidationFileError(
            f"Archivo demasiado pequeño ({size_bytes} bytes). "
            f"Mínimo requerido: {_MIN_SIZE_BYTES} bytes."
        )

    probe = await _ffprobe(path)

    video_streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
    if not video_streams:
        raise ValidationFileError("ffprobe no encontró streams de video en el archivo.")

    vs = video_streams[0]
    codec = vs.get("codec_name", "unknown")

    fmt = probe.get("format", {})
    duration_raw = fmt.get("duration") or vs.get("duration", "0")
    try:
        duration_seconds = max(0, int(float(duration_raw)))
    except (ValueError, TypeError):
        duration_seconds = 0

    if duration_seconds <= 0:
        raise ValidationFileError(
            f"Duración inválida ({duration_raw}s). El video no tiene duración detectable."
        )

    if duration_seconds > _MAX_DURATION_HOURS * 3600:
        raise ValidationFileError(
            f"Video demasiado largo ({duration_seconds}s). Máximo: {_MAX_DURATION_HOURS}h."
        )

    meta = VideoMeta(
        size_bytes=size_bytes,
        duration_seconds=duration_seconds,
        width=int(vs.get("width", 0)),
        height=int(vs.get("height", 0)),
        codec=codec,
    )
    log.info("validation_ok", path=str(path), size_bytes=meta.size_bytes,
             duration_s=meta.duration_seconds, codec=meta.codec)
    return meta


async def _ffprobe(path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_streams", "-show_format",
        str(path),
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)

    if proc.returncode != 0:
        raise ValidationFileError(
            f"ffprobe falló (código {proc.returncode}): "
            f"{stderr.decode(errors='replace')[:300]}"
        )
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as e:
        raise ValidationFileError(f"No se pudo parsear salida de ffprobe: {e}") from e

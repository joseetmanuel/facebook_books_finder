"""
Casos de uso: ProcessSingleUrl y ProcessBatchUrls.
Mapeo del orquestador process_urls() del script original.
"""
from __future__ import annotations
import re
from datetime import datetime
from uuid import UUID

from ..interfaces import IJobRepository, ITaskDispatcher
from ..dtos import JobDTO
from ...core.exceptions import ValidationError
from ...core.logging import get_logger
from ...domain.value_objects.category import CATEGORIES

log = get_logger(__name__)

ALLOWED_DOMAINS = [
    "facebook.com", "fb.watch", "tiktok.com",
    "instagram.com", "x.com", "twitter.com",
    "youtube.com", "youtu.be",
]
MAX_BATCH_URLS = 200


def _validate_url(url: str) -> str:
    url = url.strip()
    if not re.match(r"^https?://", url):
        raise ValidationError(f"URL inválida: {url}")
    domain = re.sub(r"^https?://(?:www\.)?", "", url).split("/")[0].lower()
    if not any(domain.endswith(d) for d in ALLOWED_DOMAINS):
        raise ValidationError(f"Dominio no permitido: {domain}")
    return url


class ProcessSingleUrl:
    def __init__(self, job_repo: IJobRepository, dispatcher: ITaskDispatcher):
        self._jobs = job_repo
        self._dispatcher = dispatcher

    async def execute(self, user_id: UUID, url: str) -> JobDTO:
        validated_url = _validate_url(url)
        job = await self._jobs.create(user_id, type_="single", total_items=1)
        items = await self._jobs.create_items(job.id, user_id, [validated_url])
        await self._dispatcher.ensure_queue(str(user_id))
        await self._dispatcher.enqueue(str(user_id), items[0].id)
        log.info("single_url_enqueued", job_id=str(job.id), user_id=str(user_id))
        return job


class ProcessBatchUrls:
    def __init__(self, job_repo: IJobRepository, dispatcher: ITaskDispatcher):
        self._jobs = job_repo
        self._dispatcher = dispatcher

    async def execute(self, user_id: UUID, raw_content: str) -> JobDTO:
        lines = [l.strip() for l in raw_content.splitlines() if l.strip()]
        if not lines:
            raise ValidationError("El archivo no contiene URLs.")
        if len(lines) > MAX_BATCH_URLS:
            raise ValidationError(f"Máximo {MAX_BATCH_URLS} URLs por lote. Enviadas: {len(lines)}")

        urls = [_validate_url(l) for l in lines]
        job = await self._jobs.create(user_id, type_="batch", total_items=len(urls))
        items = await self._jobs.create_items(job.id, user_id, urls)
        await self._dispatcher.ensure_queue(str(user_id))
        for item in items:
            await self._dispatcher.enqueue(str(user_id), item.id)

        log.info("batch_enqueued", job_id=str(job.id), user_id=str(user_id), count=len(urls))
        return job

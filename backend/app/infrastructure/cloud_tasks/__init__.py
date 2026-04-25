"""Implementación Cloud Tasks de ITaskDispatcher."""
from __future__ import annotations

import asyncio
import functools
import json
from uuid import UUID

from google.api_core.exceptions import AlreadyExists
from google.cloud import tasks_v2

from app.application.interfaces.tasks import ITaskDispatcher
from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)


class CloudTasksDispatcher(ITaskDispatcher):
    def __init__(self):
        self._settings = get_settings()
        self._client = tasks_v2.CloudTasksClient()

    def _run_sync(self, fn, *args, **kwargs):
        loop = asyncio.get_event_loop()
        return loop.run_in_executor(None, functools.partial(fn, *args, **kwargs))

    def _queue_name(self, user_id: str) -> str:
        return f"fbf-{user_id.replace('-', '')[:8]}"

    def _parent(self) -> str:
        s = self._settings
        return self._client.common_location_path(s.gcp_project_id, s.gcp_region)

    def _queue_path(self, queue_id: str) -> str:
        s = self._settings
        return self._client.queue_path(s.gcp_project_id, s.gcp_region, queue_id)

    async def ensure_queue(self, user_id: str) -> str:
        queue_id = self._queue_name(user_id)
        queue = tasks_v2.Queue(
            name=self._queue_path(queue_id),
            rate_limits=tasks_v2.RateLimits(max_dispatches_per_second=1),
            retry_config=tasks_v2.RetryConfig(max_attempts=3),
        )
        try:
            await self._run_sync(
                self._client.create_queue,
                request={"parent": self._parent(), "queue": queue},
            )
            log.info("cloud_tasks_queue_created", queue_id=queue_id)
        except AlreadyExists:
            pass
        return queue_id

    async def enqueue(self, user_id: str, job_item_id: UUID) -> None:
        s = self._settings
        queue_id = self._queue_name(user_id)
        worker_endpoint = f"{s.worker_url.rstrip('/')}/internal/process"
        payload = json.dumps({"job_item_id": str(job_item_id)}).encode()
        task = tasks_v2.Task(
            http_request=tasks_v2.HttpRequest(
                http_method=tasks_v2.HttpMethod.POST,
                url=worker_endpoint,
                headers={"Content-Type": "application/json"},
                body=payload,
                oidc_token=tasks_v2.OidcToken(
                    service_account_email=s.tasks_sa_email,
                    audience=s.worker_url,
                ),
            ),
        )
        await self._run_sync(
            self._client.create_task,
            request={"parent": self._queue_path(queue_id), "task": task},
        )
        log.info("cloud_tasks_enqueued", job_item_id=str(job_item_id), queue=queue_id)

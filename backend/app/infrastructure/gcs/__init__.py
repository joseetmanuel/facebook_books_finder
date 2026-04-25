"""Implementación GCS de IStorageClient."""
from __future__ import annotations

import asyncio
import datetime
import functools
from pathlib import Path

from google.cloud import storage as gcs_lib

from app.application.interfaces.storage import IStorageClient
from app.core.config import get_settings
from app.core.exceptions import StorageError
from app.core.logging import get_logger

log = get_logger(__name__)


class GCSStorageClient(IStorageClient):
    def __init__(self):
        settings = get_settings()
        self._bucket_name = settings.gcs_bucket
        self._signed_url_ttl = settings.signed_url_ttl
        self._client = gcs_lib.Client()
        self._bucket = self._client.bucket(self._bucket_name)

    def _run_sync(self, fn, *args, **kwargs):
        loop = asyncio.get_event_loop()
        return loop.run_in_executor(None, functools.partial(fn, *args, **kwargs))

    async def upload_file(self, source_path: str, destination: str) -> str:
        blob = self._bucket.blob(destination)
        try:
            await self._run_sync(blob.upload_from_filename, source_path)
            gcs_path = f"gs://{self._bucket_name}/{destination}"
            log.info("gcs_upload_ok", source=source_path, dest=gcs_path,
                     size_bytes=Path(source_path).stat().st_size)
            return gcs_path
        except Exception as e:
            raise StorageError(f"Error subiendo {source_path}: {e}") from e

    async def generate_signed_url(self, gcs_path: str, ttl_seconds: int = 900) -> str:
        blob_name = gcs_path.removeprefix(f"gs://{self._bucket_name}/")
        blob = self._bucket.blob(blob_name)
        try:
            url = await self._run_sync(
                blob.generate_signed_url,
                expiration=datetime.timedelta(seconds=ttl_seconds),
                method="GET", version="v4",
            )
            return url
        except Exception as e:
            raise StorageError(f"Error generando signed URL para {gcs_path}: {e}") from e

    async def delete_object(self, gcs_path: str) -> None:
        blob_name = gcs_path.removeprefix(f"gs://{self._bucket_name}/")
        blob = self._bucket.blob(blob_name)
        try:
            await self._run_sync(blob.delete)
            log.info("gcs_delete_ok", path=gcs_path)
        except Exception as e:
            if "404" in str(e) or "Not Found" in str(e):
                log.warning("gcs_delete_not_found", path=gcs_path)
                return
            raise StorageError(f"Error eliminando {gcs_path}: {e}") from e

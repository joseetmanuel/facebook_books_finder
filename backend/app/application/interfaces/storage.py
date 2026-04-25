from abc import ABC, abstractmethod


class IStorageClient(ABC):
    @abstractmethod
    async def upload_file(self, source_path: str, destination: str) -> str:
        """Sube un archivo local a GCS. Retorna la ruta GCS."""

    @abstractmethod
    async def generate_signed_url(self, gcs_path: str, ttl_seconds: int = 900) -> str:
        """Genera signed URL V4."""

    @abstractmethod
    async def delete_object(self, gcs_path: str) -> None:
        """Elimina objeto de GCS."""

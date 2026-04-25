from abc import ABC, abstractmethod
from uuid import UUID


class ITaskDispatcher(ABC):
    @abstractmethod
    async def ensure_queue(self, user_id: str) -> str:
        """Crea la cola del usuario si no existe. Idempotente. Retorna nombre."""

    @abstractmethod
    async def enqueue(self, user_id: str, job_item_id: UUID) -> None:
        """Encola una tarea de procesamiento para el job_item dado."""

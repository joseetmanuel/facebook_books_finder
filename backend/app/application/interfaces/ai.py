from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class GeminiAnalysis:
    summary: str
    category: str
    books: list[dict]   # [{"titulo": ..., "autor": ...}]


class IGeminiClient(ABC):
    @abstractmethod
    async def analyze_video(self, video_path: str, size_bytes: int) -> GeminiAnalysis:
        """Analiza video (inline si ≤20MB, Files API si mayor). Retorna análisis."""

"""Implementación Gemini de IGeminiClient."""
from __future__ import annotations

import asyncio
import functools
import json

import google.generativeai as genai
from google.generativeai.types import HarmBlockThreshold, HarmCategory

from app.application.interfaces.ai import GeminiAnalysis, IGeminiClient
from app.core.config import get_settings
from app.core.exceptions import GeminiError
from app.core.logging import get_logger
from app.domain.value_objects.category import normalize_category

log = get_logger(__name__)

_INLINE_THRESHOLD_BYTES = 20 * 1024 * 1024

_SYSTEM_PROMPT = """
Eres un asistente que analiza videos cortos de redes sociales.
Dado el video, responde ÚNICAMENTE con un JSON válido con esta estructura:
{
  "summary": "<resumen en español, máx 200 palabras>",
  "category": "<una de: General, Ejercicio, Programación, Donde Comer, Dieta, Que Ver, Viajes, Diversión>",
  "books": [{"titulo": "<título exacto>", "autor": "<autor o vacío>"}, ...]
}
- Si no se mencionan libros, "books" debe ser [].
- No incluyas explicaciones fuera del JSON.
""".strip()

_SAFETY = {
    HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
}


class GeminiClient(IGeminiClient):
    def __init__(self):
        settings = get_settings()
        genai.configure(api_key=settings.gemini_api_key)
        self._model = genai.GenerativeModel(
            model_name=settings.gemini_model,
            system_instruction=_SYSTEM_PROMPT,
            generation_config={
                "max_output_tokens": settings.gemini_max_output_tokens,
                "response_mime_type": "application/json",
            },
        )

    def _run_sync(self, fn, *args, **kwargs):
        loop = asyncio.get_event_loop()
        return loop.run_in_executor(None, functools.partial(fn, *args, **kwargs))

    async def analyze_video(self, video_path: str, size_bytes: int) -> GeminiAnalysis:
        try:
            if size_bytes <= _INLINE_THRESHOLD_BYTES:
                return await self._analyze_inline(video_path)
            return await self._analyze_files_api(video_path)
        except GeminiError:
            raise
        except Exception as e:
            raise GeminiError(f"Error en Gemini: {e}") from e

    async def _analyze_inline(self, video_path: str) -> GeminiAnalysis:
        with open(video_path, "rb") as f:
            video_bytes = f.read()
        response = await self._run_sync(
            self._model.generate_content,
            [{"mime_type": "video/mp4", "data": video_bytes}, "Analiza este video."],
            safety_settings=_SAFETY,
        )
        return self._parse_response(response.text)

    async def _analyze_files_api(self, video_path: str) -> GeminiAnalysis:
        log.info("gemini_files_api_upload", path=video_path)
        uploaded = await self._run_sync(genai.upload_file, video_path, mime_type="video/mp4")
        for _ in range(30):
            f = await self._run_sync(genai.get_file, uploaded.name)
            if f.state.name == "ACTIVE":
                break
            await asyncio.sleep(5)
        else:
            raise GeminiError("Files API: timeout esperando estado ACTIVE")
        response = await self._run_sync(
            self._model.generate_content,
            [uploaded, "Analiza este video."],
            safety_settings=_SAFETY,
        )
        await self._run_sync(genai.delete_file, uploaded.name)
        return self._parse_response(response.text)

    @staticmethod
    def _parse_response(text: str) -> GeminiAnalysis:
        try:
            text = text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            data = json.loads(text)
            return GeminiAnalysis(
                summary=data.get("summary", ""),
                category=normalize_category(data.get("category", "general")),
                books=data.get("books", []),
            )
        except Exception as e:
            raise GeminiError(f"No se pudo parsear respuesta de Gemini: {e}\n{text}") from e

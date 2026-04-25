"""Categorías fijas — preservadas del script original."""
from __future__ import annotations

CATEGORIES: dict[str, dict] = {
    "general":      {"display_name": "General",      "icon": "bi-film",       "sort": 0},
    "ejercicio":    {"display_name": "Ejercicio",     "icon": "bi-activity",   "sort": 1},
    "programacion": {"display_name": "Programación",  "icon": "bi-code-slash", "sort": 2},
    "donde_comer":  {"display_name": "Donde Comer",   "icon": "bi-cup-hot",    "sort": 3},
    "dieta":        {"display_name": "Dieta",          "icon": "bi-apple",      "sort": 4},
    "que_ver":      {"display_name": "Que Ver",        "icon": "bi-tv",         "sort": 5},
    "viajes":       {"display_name": "Viajes",         "icon": "bi-airplane",   "sort": 6},
    "diversion":    {"display_name": "Diversión",      "icon": "bi-balloon",    "sort": 7},
}

# Mapa display_name → code (para normalizar salida de Gemini)
_DISPLAY_TO_CODE = {v["display_name"].lower(): k for k, v in CATEGORIES.items()}
# También por alias originales del script (por retrocompatibilidad)
_DISPLAY_TO_CODE.update({
    "ejercicio": "ejercicio",
    "programación": "programacion",
    "donde comer": "donde_comer",
    "dieta": "dieta",
    "que ver": "que_ver",
    "viajes": "viajes",
    "diversión": "diversion",
    "general": "general",
})


def normalize_category(raw: str) -> str:
    """Convierte respuesta de Gemini a code de categoría. Fallback: 'general'."""
    if not raw:
        return "general"
    key = raw.strip().lower()
    # Primero: check directo por code (ej. "programacion", "donde_comer")
    if key in CATEGORIES:
        return key
    # Segundo: buscar por display name o alias
    return _DISPLAY_TO_CODE.get(key, "general")

"""Excepciones de dominio y aplicación."""


class FBFBaseError(Exception):
    """Base para todas las excepciones de la app."""


# Auth
class AuthError(FBFBaseError):
    status_code: int = 401


class ForbiddenError(FBFBaseError):
    status_code: int = 403


class NotAllowlistedError(ForbiddenError):
    """Email no está en la allowlist activa."""


class AdminRequiredError(ForbiddenError):
    """Operación requiere rol admin."""


# Dominio
class NotFoundError(FBFBaseError):
    status_code: int = 404


class ConflictError(FBFBaseError):
    status_code: int = 409


class ValidationError(FBFBaseError):
    status_code: int = 422


# Procesamiento
class DownloadError(FBFBaseError):
    """Error en yt-dlp."""


class ValidationFileError(FBFBaseError):
    """El archivo descargado no pasa validación (tamaño, mime, duración)."""


class GeminiError(FBFBaseError):
    """Error en llamada a Gemini."""


class StorageError(FBFBaseError):
    """Error en Cloud Storage."""

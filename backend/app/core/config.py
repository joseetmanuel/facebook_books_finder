"""Configuración centralizada via pydantic-settings."""
from __future__ import annotations
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    print(format(model_config))
    # Entorno
    environment: str = "dev"

    # Base de datos
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "fbf"
    db_user: str = "fbf"
    db_password: str = "80neOT4MCfvLcRcg8oKsxi1r10ZX"
    cloud_sql_conn: str = "personales-460303:us-central1:fbf-dev-pg"          # nombre de conexión Cloud SQL proxy

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@/{self.db_name}?host=/cloudsql/{self.cloud_sql_conn}"
        )

    # GCS
    gcs_bucket: str = "fbf-media-dev"

    # Gemini
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_max_output_tokens: int = 800

    # Firebase
    firebase_admin_key: str = ""      # JSON string o ruta al archivo

    # Cloud Tasks
    gcp_project_id: str = ""
    gcp_region: str = "us-central1"
    worker_url: str = ""
    tasks_sa_email: str = ""

    # Seguridad
    allowlist_refresh_interval: int = 60   # segundos
    signed_url_ttl: int = 900              # 15 min

    # Rate limiting
    rate_limit_enqueue_per_min: int = 200

    # Worker – dominios permitidos para yt-dlp
    allowed_domains: list[str] = [
        "facebook.com", "fb.watch",
        "tiktok.com",
        "instagram.com",
        "x.com", "twitter.com",
        "youtube.com", "youtu.be",
    ]

    # Canary
    canary_url: str = "https://www.youtube.com/shorts/dQw4w9WgXcQ"


@lru_cache
def get_settings() -> Settings:
    return Settings()

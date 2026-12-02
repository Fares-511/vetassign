"""Application configuration loaded from environment variables and `.env` files."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed environment settings for VetAssign AI."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "VetAssign"
    APP_VERSION: str = "1.0.0"

    # Free Cloud LLM Providers (NO local LLMs)
    LLM_PROVIDER: Literal["gemini", "groq"] = "gemini"
    GEMINI_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Free External Scientific Literature APIs
    NCBI_EMAIL: str = "vetassign@university.edu"
    NCBI_API_KEY: str = ""

    # Document & PDF Settings
    PDF_ENGINE: Literal["auto", "weasyprint", "libreoffice", "reportlab"] = "auto"

    # Storage & Database
    DATABASE_PATH: str = "storage/vetassign.db"
    STORAGE_DIR: str = "storage"

    # CORS
    CORS_ORIGINS: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")

    @property
    def effective_gemini_key(self) -> str:
        return (self.GEMINI_API_KEY or self.GOOGLE_API_KEY or "").strip()

    @property
    def effective_groq_key(self) -> str:
        return (self.GROQ_API_KEY or "").strip()

    @property
    def has_gemini(self) -> bool:
        return bool(self.effective_gemini_key)

    @property
    def has_groq(self) -> bool:
        return bool(self.effective_groq_key)

    @property
    def active_providers(self) -> list[str]:
        providers: list[str] = []
        if self.LLM_PROVIDER == "gemini":
            if self.has_gemini:
                providers.append("gemini")
            if self.has_groq:
                providers.append("groq")
        else:
            if self.has_groq:
                providers.append("groq")
            if self.has_gemini:
                providers.append("gemini")
        return providers

    @property
    def storage_root(self) -> Path:
        raw = Path(self.STORAGE_DIR)
        return raw if raw.is_absolute() else (BACKEND_DIR / raw).resolve()

    @property
    def logos_dir(self) -> Path:
        return self.storage_root / "logos"

    @property
    def jobs_dir(self) -> Path:
        return self.storage_root / "jobs"

    @property
    def db_path(self) -> Path:
        raw = Path(self.DATABASE_PATH)
        return raw if raw.is_absolute() else (BACKEND_DIR / raw).resolve()

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def ensure_directories(self) -> None:
        self.storage_root.mkdir(parents=True, exist_ok=True)
        self.logos_dir.mkdir(parents=True, exist_ok=True)
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings

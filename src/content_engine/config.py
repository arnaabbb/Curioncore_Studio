"""Application configuration loaded from environment variables and .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings for the AI Research & Design Studio."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    brand_handle: str = "@curioncore"
    brand_name: str = "CurionCore"
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream"

    llm_provider: Literal["gemini", "groq", "ollama", "mock"] = "mock"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3-flash-preview"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    openalex_email: str = ""

    default_lead_magnet_url: str = "https://gumroad.com"
    default_affiliate_note: str = "Link in bio for the full research breakdown & free tracker"

    base_dir: Path = Field(default_factory=lambda: Path.cwd())

    @property
    def data_dir(self) -> Path:
        return self.base_dir / "data"

    @property
    def drafts_dir(self) -> Path:
        return self.data_dir / "drafts"

    @property
    def experiences_dir(self) -> Path:
        return self.data_dir / "experiences"

    @property
    def exports_dir(self) -> Path:
        return self.base_dir / "output" / "exports"

    def ensure_directories(self) -> None:
        """Create workspace data and export directories if missing."""
        self.drafts_dir.mkdir(parents=True, exist_ok=True)
        self.experiences_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    settings = Settings()
    settings.ensure_directories()
    return settings

"""Configuration for the standalone CurionCore Mobile PWA."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class MobileSettings(BaseSettings):
    """Settings loaded from mobile_app/.env (or parent .env if missing)."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    brand_name: str = "CurionCore"
    brand_handle: str = "@curioncore"
    theme: Literal["journal_cream", "dark_noir", "swiss_contrast"] = "journal_cream"

    llm_provider: Literal["gemini", "mock"] = "mock"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3-flash-preview"
    openalex_email: str = ""

    base_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent)

    @property
    def drafts_dir(self) -> Path:
        return self.base_dir / "data" / "drafts"

    @property
    def exports_dir(self) -> Path:
        return self.base_dir / "data" / "exports"

    def ensure_directories(self) -> None:
        self.drafts_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_mobile_settings() -> MobileSettings:
    settings = MobileSettings()
    settings.ensure_directories()
    return settings

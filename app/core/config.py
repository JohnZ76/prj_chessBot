import sys
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_stockfish_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "stockfish.exe"
    return Path(r"C:\stockfish\stockfish.exe")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    stockfish_path: Path | None = Field(default_factory=default_stockfish_path)
    stockfish_depth: int = Field(default=12, ge=1, le=30)
    stockfish_time_limit: float = Field(default=0.2, gt=0, le=10)
    openai_api_key: str = Field(default="")
    openai_model: str = Field(default="gpt-4o-mini")
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.0-flash")
    ai_style_provider: str = Field(default="openai")
    ai_style_timeout: float = Field(default=30.0, gt=0, le=120)


settings = Settings()

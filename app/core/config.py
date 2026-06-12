from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    stockfish_path: Path | None = Field(default=Path(r"C:\stockfish\stockfish.exe"))
    stockfish_depth: int = Field(default=12, ge=1, le=30)
    stockfish_time_limit: float = Field(default=0.2, gt=0, le=10)


settings = Settings()

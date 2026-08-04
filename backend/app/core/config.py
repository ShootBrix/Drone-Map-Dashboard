from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://drone:drone@localhost:5432/dronedb"
    cors_origins: list[str] = ["http://localhost:4200"]
    sample_data_path: str = "data/sample_drones.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()

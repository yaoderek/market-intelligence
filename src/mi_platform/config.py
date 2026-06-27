from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MI_", env_file=".env", extra="ignore")

    data_dir: Path = Field(default=Path("data/runtime"))
    database_path: Path = Field(default=Path("data/runtime/market_intelligence.db"))
    openai_api_key: str | None = Field(default=None)
    openai_model: str = Field(default="gpt-5.5")
    use_openai_committee: bool = Field(default=False)

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings

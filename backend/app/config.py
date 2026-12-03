from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    database_url: str = "sqlite:///./guildforge.db"

    max_negotiation_rounds: int = 3
    max_output_tokens: int = 1024
    max_agent_calls_per_event: int = 3
    per_agent_token_budget: int = 20000
    gemini_timeout_seconds: int = 15
    mock_gemini: bool = False

    environment: str = "development"
    cors_origins: str = "*"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()

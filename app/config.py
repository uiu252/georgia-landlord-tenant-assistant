from typing import Literal

from pydantic import PositiveFloat
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    openai_api_key: str = ""
    openai_model: str = ""
    generation_provider: Literal["openai", "anthropic"] = "openai"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    llm_timeout_seconds: PositiveFloat = 30.0

    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_embedding_model: Literal["sentence-transformers/all-MiniLM-L6-v2"] = (
        "sentence-transformers/all-MiniLM-L6-v2"
    )
    courtlistener_api_token: str = ""

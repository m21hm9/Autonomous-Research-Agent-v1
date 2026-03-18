from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Agentic Paper Reader"
    app_env: str = "dev"

    supabase_url: str | None = None
    supabase_service_role_key: str | None = None

    semantic_scholar_api_key: str | None = None

    deepseek_api_key: str | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_chat_model: str = "deepseek-chat"
    deepseek_embedding_model: str = "text-embedding-3-small"

    tavily_api_key: str | None = None

    embedding_dim: int = 1536

    prompts_md_path: str | None = None

    host: str = "127.0.0.1"
    port: int = 8000


settings = Settings()


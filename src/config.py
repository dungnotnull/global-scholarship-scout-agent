"""Application configuration ? loaded from .env and environment variables."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Global application settings loaded from .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM Provider
    llm_provider: str = "claude"  # claude | openai | gemini | ollama
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    google_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"

    # LLM Model overrides
    claude_model: str = "claude-sonnet-4-6"
    openai_model: str = "gpt-4o"
    gemini_model: str = "gemini-1.5-pro"

    # Database
    db_path: str = "data/scholarships.db"

    # ChromaDB
    chroma_persist_dir: str = "data/chroma_db"
    enable_semantic_search: bool = False

    # Embedding model
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Crawler
    crawl_delay_seconds: float = 2.0
    crawl_max_concurrent: int = 3
    crawl_user_agent: str = "GlobalScholarshipScout/0.1"
    crawl_respect_robots_txt: bool = True
    crawl_timeout_seconds: int = 30
    crawl_retry_attempts: int = 3

    # Scheduler
    scheduler_daily_hour: int = 3
    scheduler_weekly_day: str = "mon"

    # Alert settings
    alert_email_enabled: bool = False
    alert_smtp_host: str = ""
    alert_smtp_port: int = 587
    alert_smtp_user: str = ""
    alert_smtp_pass: str = ""
    alert_from_address: str = ""
    alert_to_address: str = ""

    # Application
    log_level: str = "INFO"
    log_file: str = "data/app.log"

    @property
    def db_path_resolved(self) -> Path:
        return Path(self.db_path)

    @property
    def chroma_path_resolved(self) -> Path:
        return Path(self.chroma_persist_dir)


settings = Settings()

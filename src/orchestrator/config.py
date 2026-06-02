"""Configuration management for the business process orchestrator."""

from __future__ import annotations

from enum import Enum
from functools import lru_cache
from typing import TYPE_CHECKING

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

if TYPE_CHECKING:
    pass


class AppMode(str, Enum):
    """Application running mode."""
    PRODUCTION = "production"
    DEMO = "demo"


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    ANTHROPIC = "anthropic"
    OPENAI = "openai"


class Settings(BaseSettings):
    """Configuration settings loaded from environment or .env file."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        case_sensitive=False,
    )

    # Core Application Configuration
    app_mode: AppMode = Field(
        default=AppMode.DEMO,
        description="Application mode: 'production' or 'demo'",
    )
    debug: bool = Field(default=False, description="Enable debug logging and reloading")
    log_level: str = Field(default="INFO", description="Logging level")

    # DB & Storage Settings
    database_url: str = Field(
        default="sqlite+aiosqlite:///./orchestrator_demo.db",
        description="Database connection URL",
    )

    # LLM Settings
    llm_primary_provider: LLMProvider = Field(
        default=LLMProvider.OPENAI,
        description="Primary LLM provider (default: OpenAI for structured details)",
    )
    llm_fallback_provider: LLMProvider = Field(
        default=LLMProvider.ANTHROPIC,
        description="Fallback LLM provider if primary fails",
    )
    anthropic_api_key: SecretStr = Field(
        default=SecretStr(""),
        description="Anthropic Claude API key",
    )
    openai_api_key: SecretStr = Field(
        default=SecretStr(""),
        description="OpenAI API key",
    )

    # FastAPI Server Configuration
    api_host: str = Field(default="0.0.0.0", description="API server host")
    api_port: int = Field(default=8002, description="API server port")

    @property
    def is_demo(self) -> bool:
        """Check if running in demo mode."""
        return self.app_mode == AppMode.DEMO

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.app_mode == AppMode.PRODUCTION


@lru_cache
def get_settings() -> Settings:
    """Retrieve the cached singleton application settings instance."""
    return Settings()

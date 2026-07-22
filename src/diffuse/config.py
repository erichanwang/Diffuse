"""Application configuration — loaded exclusively from environment variables.

Uses pydantic-settings (BaseSettings) with .env file support for local dev.
"""

from typing import ClassVar

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables only.

    Never hardcode secrets — all values come from the environment.
    """

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./diffuse.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT authentication (RS256 asymmetric)
    JWT_PUBLIC_KEY_PEM: str = ""
    JWT_PRIVATE_KEY_PEM: str = ""
    JWT_ALGORITHM: str = "RS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15

    # CORS
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000"]

    # Logging
    LOG_LEVEL: str = "INFO"

    # External APIs
    MANIFOLD_API_BASE: str = "https://api.manifold.markets/v0"
    POLYMARKET_CLOB_BASE: str = "https://clob.polymarket.com/"
    POLYMARKET_GAMMA_BASE: str = "https://gamma-api.polymarket.com/"

    # pydantic-settings configuration
    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


# Singleton instance
settings = Settings()

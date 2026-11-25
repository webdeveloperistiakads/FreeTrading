"""Settings loaded from environment variables (pydantic-settings).

Phase: 1
"""

from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENV: str = "development"
    DEBUG: bool = True
    API_BASE_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:3000"]

    DATABASE_URL: str = "postgresql+asyncpg://freya:freya@localhost:5432/freya"
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    MEILI_URL: str = "http://localhost:7700"
    MEILI_MASTER_KEY: str = "change-me"

    STORAGE_BACKEND: str = "local"
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_BUCKET: str = "freya-dev"
    S3_ACCESS_KEY: str = "minio"
    S3_SECRET_KEY: str = "minio12345"  # noqa: S105  (dev placeholder)
    S3_REGION: str = "auto"

    JWT_SECRET: str = "change-me-to-a-long-random-string"  # noqa: S105  (dev placeholder)
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 30
    COOKIE_DOMAIN: str = "localhost"
    COOKIE_SECURE: bool = False

    SMS_PROVIDER: str = "fake"
    SMS_API_KEY: str = ""
    SMS_SENDER_ID: str = "FREYA"
    EMAIL_PROVIDER: str = "fake"
    EMAIL_FROM: str = "no-reply@example.com"

    COURIER_DEFAULT: str = "fake"
    PATHAO_CLIENT_ID: str = ""
    PATHAO_CLIENT_SECRET: str = ""
    STEADFAST_API_KEY: str = ""
    STEADFAST_SECRET: str = ""
    REDX_TOKEN: str = ""

    PAYMENT_BKASH_ENABLED: bool = False
    PAYMENT_NAGAD_ENABLED: bool = False

    TIMEZONE: str = "Asia/Dhaka"
    CURRENCY: str = "BDT"
    SENTRY_DSN: str = ""

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

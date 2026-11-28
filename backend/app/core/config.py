"""Settings loaded from environment variables (pydantic-settings).

Phase: 1
"""

from functools import lru_cache
from typing import Annotated, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Only accepted when ENV=development. The frontend uses the same text for a local API.
LOCAL_RENDER_KEY = "freya-local-page-builds-only"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ENV: str = "development"
    DEBUG: bool = True
    API_PORT: int = 8010
    API_BASE_URL: str = "http://localhost:8010"
    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    # How many proxies of ours stand in front of the API and add to X-Forwarded-For (nginx = 1,
    # a CDN in front of nginx = 2). 0 = none: the header is ignored. Anything a visitor writes
    # into the header is left of what our proxies add, so it is never believed.
    TRUSTED_PROXY_HOPS: int = Field(default=1, ge=0, le=5)

    DATABASE_URL: str = "postgresql+asyncpg://freya:freya@localhost:5432/freya"
    DATABASE_READ_URL: str = ""
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_STATEMENT_TIMEOUT_MS: int = 10_000
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    MEILI_URL: str = "http://localhost:7700"
    MEILI_MASTER_KEY: str = "change-me"  # noqa: S105  (dev placeholder)
    # "fake" keeps the search index in memory (development, tests); "meili" uses Meilisearch.
    SEARCH_PROVIDER: str = "fake"
    SEARCH_INDEX_NAME: str = "products"

    STORAGE_BACKEND: str = "local"
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_BUCKET: str = "freya-dev"
    S3_PUBLIC_BUCKET: str = "freya-public"
    S3_PRIVATE_BUCKET: str = "freya-private"
    S3_ACCESS_KEY: str = "minio"
    S3_SECRET_KEY: str = "minio12345"  # noqa: S105  (dev placeholder)
    S3_REGION: str = "auto"
    CDN_BASE_URL: str = ""
    SIGNED_URL_SECONDS: int = 300
    UPLOAD_MAX_BYTES: int = 5 * 1024 * 1024

    JWT_SECRET: str = "change-me-to-a-long-random-string"  # noqa: S105  (dev placeholder)
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 30
    COOKIE_DOMAIN: str = "localhost"
    COOKIE_SECURE: bool = False
    CSRF_ENABLED: bool = True
    DEV_FIXED_OTP: str = ""
    GOOGLE_ENABLED: bool = False
    GOOGLE_CLIENT_ID: str = ""

    SMS_PROVIDER: str = "fake"
    SMS_FALLBACK_PROVIDER: str = ""
    SMS_API_KEY: str = ""
    SMS_SENDER_ID: str = "FREYA"
    EMAIL_PROVIDER: str = "fake"
    # Empty = no-reply@<the domain of SITE_URL>.
    EMAIL_FROM: str = ""

    # "fake" books and tracks nothing real (development, tests); "live" calls the courier APIs.
    COURIERS_MODE: str = "fake"
    # A product with this many units or fewer left counts as low stock.
    LOW_STOCK_THRESHOLD: int = 5
    PATHAO_BASE_URL: str = ""
    PATHAO_STORE_ID: str = ""
    PATHAO_CLIENT_ID: str = ""
    PATHAO_CLIENT_SECRET: str = ""
    PATHAO_WEBHOOK_SECRET: str = ""
    STEADFAST_BASE_URL: str = ""
    STEADFAST_API_KEY: str = ""
    STEADFAST_SECRET: str = ""
    STEADFAST_WEBHOOK_TOKEN: str = ""
    REDX_BASE_URL: str = ""
    REDX_TOKEN: str = ""
    REDX_PICKUP_STORE_ID: str = ""
    REDX_WEBHOOK_SECRET: str = ""

    PAYMENT_BKASH_ENABLED: bool = False
    PAYMENT_NAGAD_ENABLED: bool = False

    # Placeholders until the owner confirms the real values.
    RETURN_WINDOW_DAYS: int = Field(default=7, ge=0, le=90)
    MIN_PAYOUT_POISHA: int = Field(default=50_000, ge=1)
    PAYOUT_WEEKDAY: str = "sunday"
    INSIDE_DHAKA_FEE_POISHA: int = 6000
    OUTSIDE_DHAKA_FEE_POISHA: int = 12000
    DEFAULT_COMMISSION_BPS: int = Field(default=1000, ge=0, le=10_000)
    # The website's own server sends this key with its page requests (header X-Freya-Server-Key)
    # so that building pages is never rate limited. The same value goes into the frontend's
    # SERVER_RENDER_KEY. In development a fixed local value is used when empty.
    SERVER_RENDER_KEY: str = ""
    # The public address of the site, as customers read it (SMS, invoices, emails, links). The one
    # place the backend knows a domain. FRONTEND_URL is where the website runs (CORS, pictures).
    SITE_URL: str = "https://freyatradingbd.com"
    # auto = WeasyPrint when its system libraries are installed, else an installed Chrome or Edge
    # (development on Windows). Or force: weasyprint, chromium, fake.
    PDF_RENDERER: str = "auto"
    CHROME_PATH: str = ""

    TIMEZONE: str = "Asia/Dhaka"
    CURRENCY: str = "BDT"
    SENTRY_DSN: str = ""

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def site_domain(self) -> str:
        """https://www.example.com/x -> example.com"""
        return urlsplit(self.SITE_URL).netloc.removeprefix("www.")

    @property
    def support_email(self) -> str:
        return f"support@{self.site_domain}"

    @property
    def email_from(self) -> str:
        return self.EMAIL_FROM or f"no-reply@{self.site_domain}"

    @property
    def server_render_key(self) -> str:
        if self.SERVER_RENDER_KEY:
            return self.SERVER_RENDER_KEY
        return LOCAL_RENDER_KEY if self.ENV == "development" else ""

    def site_link(self, path: str) -> str:
        """A full public link, for example site_link("/track")."""
        return f"{self.SITE_URL.rstrip('/')}/{path.lstrip('/')}"

    @field_validator("PAYOUT_WEEKDAY")
    @classmethod
    def _weekday(cls, value: str) -> str:
        day = value.strip().lower()
        days = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
        if day not in days:
            raise ValueError("PAYOUT_WEEKDAY must be a day of the week, for example sunday")
        return day

    @field_validator("SITE_URL")
    @classmethod
    def _full_site_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")) or not urlsplit(value).netloc:
            raise ValueError("SITE_URL must be a full address, for example https://example.com")
        return value.rstrip("/")

    @model_validator(mode="after")
    def _safe_outside_development(self) -> Self:
        if self.COURIERS_MODE not in ("fake", "live"):
            raise ValueError("COURIERS_MODE must be fake or live")
        if self.ENV == "production" and self.COURIERS_MODE != "live":
            raise ValueError("COURIERS_MODE=fake is not allowed in production")
        if self.ENV != "development":
            key = self.SERVER_RENDER_KEY
            if key and (key == LOCAL_RENDER_KEY or len(key) < 32):
                raise ValueError("SERVER_RENDER_KEY must be a long random value (32 or more)")
            if self.DEV_FIXED_OTP:
                raise ValueError("DEV_FIXED_OTP is only allowed when ENV=development")
            if self.JWT_SECRET.startswith("change-me") or len(self.JWT_SECRET) < 32:
                raise ValueError("JWT_SECRET must be set to a real secret outside development")
            if not self.COOKIE_SECURE:
                raise ValueError("COOKIE_SECURE must be true outside development")
            if not self.CSRF_ENABLED:
                raise ValueError("CSRF_ENABLED must be true outside development")
            if "*" in self.CORS_ORIGINS:
                raise ValueError("CORS_ORIGINS must name the Freya addresses, never *")
        if self.ENV == "production" and self.STORAGE_BACKEND != "s3":
            raise ValueError("STORAGE_BACKEND must be s3 in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

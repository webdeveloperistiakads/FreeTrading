"""Settings loaded from environment variables (pydantic-settings).

Phase: 1
"""

from functools import lru_cache
from typing import Annotated, Self
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app.core.sms_config import HttpSmsConfig

# Only accepted when ENV=development. The frontend uses the same text for a local API.
LOCAL_RENDER_KEY = "freya-local-page-builds-only"
# Only accepted when ENV=development, like the line above.
LOCAL_GATE_KEY = "freya-local-admin-gate-only"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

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
    # The replica is read only while it is at most this far behind and answers in time
    # (core/replica.py, docs/db-replica.md). It is asked at most once in CHECK_SECONDS.
    DB_REPLICA_MAX_LAG_SECONDS: float = Field(default=30, gt=0)
    DB_REPLICA_CHECK_SECONDS: float = Field(default=5, ge=0)
    DB_REPLICA_TIMEOUT_SECONDS: float = Field(default=2, gt=0)
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    # 0 behind a pooler in transaction mode (docs/db-pooling.md)
    DB_PREPARED_STATEMENT_CACHE_SIZE: int = Field(default=100, ge=0)
    # Safety limits of every connection of the API and the workers (core/db_limits.py).
    DB_STATEMENT_TIMEOUT_MS: int = Field(default=30_000, ge=1000)
    DB_IDLE_IN_TRANSACTION_TIMEOUT_MS: int = Field(default=15_000, ge=1000)
    DB_LOCK_TIMEOUT_MS: int = Field(default=5_000, ge=100)
    # only the jobs named in db_limits.LONG_JOBS
    DB_JOB_STATEMENT_TIMEOUT_MS: int = Field(default=300_000, ge=1000)
    # only a transaction that is waiting for an outside service
    DB_OUTSIDE_WAIT_TIMEOUT_MS: int = Field(default=120_000, ge=1000)
    # The owner role, used by migrations only. Empty: DATABASE_URL (one role for everything).
    DATABASE_MIGRATE_URL: str = ""
    # Backups (scripts/db_backup.py, docs/db-recovery.md). Empty URL: the migration role. Empty
    # folder: %LOCALAPPDATA%\freya-backups, else ~/freya-backups.
    BACKUP_DATABASE_URL: str = ""
    BACKUP_DIR: str = ""
    # the newest backup of each of the last so many days, weeks and months is kept
    BACKUP_KEEP_DAILY: int = Field(default=7, ge=1)
    BACKUP_KEEP_WEEKLY: int = Field(default=4, ge=0)
    BACKUP_KEEP_MONTHLY: int = Field(default=3, ge=0)
    # an account that may create the database of a restore drill (scripts/db_restore_drill.py)
    RESTORE_ADMIN_URL: str = ""
    # Monthly partitions (docs/db-partitioning.md): whole months kept before the current one.
    PARTITION_KEEP_MONTHS_AUDIT_LOGS: int = Field(default=24, ge=1)
    PARTITION_KEEP_MONTHS_SMS: int = Field(default=12, ge=1)
    PARTITION_KEEP_MONTHS_WEBHOOKS: int = Field(default=6, ge=1)
    PARTITION_KEEP_MONTHS_EVENTS: int = Field(default=36, ge=1)
    # where archived months are written. Empty: %LOCALAPPDATA%\\freya-archive, else ~/freya-archive
    PARTITION_ARCHIVE_DIR: str = ""
    # true: the timed job also archives and removes old months (needs DATABASE_MIGRATE_URL on the
    # worker). false: somebody runs scripts.db_partitions archive.
    PARTITION_AUTO_ARCHIVE: bool = False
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
    # Staff sign in. The key that locks away the authenticator secrets: 32 or more random
    # characters, required outside development (there it is made from JWT_SECRET when empty).
    STAFF_SECRET_KEY: str = ""
    # The private admin address (docs/admin-access.md). ADMIN_PATH_DEFAULT is read once, on a fresh
    # install; the address then lives in the database. Empty: "staff-desk" in development (anybody
    # could guess it), 32 random characters elsewhere. Outside development a guessable address
    # keeps the admin shut.
    ADMIN_PATH_DEFAULT: str = ""
    # Shared with the website's own server (the frontend's ADMIN_GATE_KEY), 32 or more random
    # characters. The admin API answers nobody else.
    ADMIN_GATE_KEY: str = ""
    # Where the office allow-list reads a visitor's address: this header, and the entry this many
    # from its right (the number of proxies in front of the WEBSITE that add to it; nginx = 1).
    # 0 = the header is ignored and the connection's own address is used (development only: on a
    # live site every visitor would look like the web server, so a switched on list admits nobody).
    # A wrong value locks everybody out, or lets a visitor claim any address.
    TRUSTED_PROXY_HEADER: str = "x-forwarded-for"
    TRUSTED_PROXY_COUNT: int = Field(default=0, ge=0, le=5)
    GOOGLE_ENABLED: bool = False
    GOOGLE_CLIENT_ID: str = ""

    # SMS. "fake" sends nothing (development, tests); "http" calls the gateway described by the
    # settings below (docs/sms-setup.md). An empty value means the default shown in the comment.
    SMS_PROVIDER: str = "fake"
    SMS_HTTP_URL: str = ""
    SMS_HTTP_METHOD: str = ""  # GET or POST (POST)
    SMS_HTTP_AUTH_STYLE: str = ""  # query, header_bearer, basic or body (body)
    SMS_HTTP_BODY_FORMAT: str = ""  # form or json (form)
    SMS_FIELD_API_KEY: str = ""  # (api_key)
    SMS_FIELD_SENDER: str = ""  # (sender_id)
    SMS_FIELD_TO: str = ""  # (to)
    SMS_FIELD_MESSAGE: str = ""  # (message)
    SMS_FIELD_REFERENCE: str = ""  # only if the gateway wants our own message id
    SMS_EXTRA_FIELDS: str = ""  # fixed fields, as type=text&label=transactional
    SMS_API_KEY: str = ""
    SMS_SENDER_ID: str = ""
    SMS_USERNAME: str = ""
    SMS_PASSWORD: str = ""
    SMS_SUCCESS_MATCH: str = ""  # a text in the answer, or json.field=value
    SMS_MESSAGE_ID_FIELD: str = ""  # where the answer holds the gateway's message id
    SMS_PHONE_FORMAT: str = ""  # plus880, 880 or local01 (880)
    SMS_TIMEOUT_SECONDS: float = Field(default=10, gt=0, le=60)
    # A second gateway, used after 3 failures in a row: empty, "http_fallback" (settings
    # SMS_FALLBACK_*) or "fake" (development only).
    SMS_FALLBACK_PROVIDER: str = ""
    SMS_FALLBACK_HTTP_URL: str = ""
    SMS_FALLBACK_HTTP_METHOD: str = ""
    SMS_FALLBACK_HTTP_AUTH_STYLE: str = ""
    SMS_FALLBACK_HTTP_BODY_FORMAT: str = ""
    SMS_FALLBACK_FIELD_API_KEY: str = ""
    SMS_FALLBACK_FIELD_SENDER: str = ""
    SMS_FALLBACK_FIELD_TO: str = ""
    SMS_FALLBACK_FIELD_MESSAGE: str = ""
    SMS_FALLBACK_FIELD_REFERENCE: str = ""
    SMS_FALLBACK_EXTRA_FIELDS: str = ""
    SMS_FALLBACK_API_KEY: str = ""
    SMS_FALLBACK_SENDER_ID: str = ""
    SMS_FALLBACK_USERNAME: str = ""
    SMS_FALLBACK_PASSWORD: str = ""
    SMS_FALLBACK_SUCCESS_MATCH: str = ""
    SMS_FALLBACK_MESSAGE_ID_FIELD: str = ""
    SMS_FALLBACK_PHONE_FORMAT: str = ""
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

    # Online payments (bKash, Nagad). Off: checkout offers cash on delivery only.
    ONLINE_PAYMENTS_ENABLED: bool = False
    # "fake" is a pretend company with its own pay page (never in production); "live" calls bKash
    # and Nagad, each only when all of its settings are filled.
    PAYMENT_PROVIDER: str = "fake"
    # How long an unpaid online order keeps its stock.
    PAYMENT_HOLD_MINUTES: int = Field(default=15, ge=1, le=120)
    BKASH_BASE_URL: str = ""
    BKASH_USERNAME: str = ""
    BKASH_PASSWORD: str = ""
    BKASH_APP_KEY: str = ""
    BKASH_APP_SECRET: str = ""
    NAGAD_BASE_URL: str = ""
    NAGAD_MERCHANT_ID: str = ""
    NAGAD_MERCHANT_PRIVATE_KEY: str = ""
    NAGAD_PG_PUBLIC_KEY: str = ""

    # Placeholders until the owner confirms the real values.
    RETURN_WINDOW_DAYS: int = Field(default=7, ge=0, le=90)
    MIN_PAYOUT_POISHA: int = Field(default=50_000, ge=1)
    PAYOUT_WEEKDAY: str = "sunday"
    INSIDE_DHAKA_FEE_POISHA: int = 6000
    OUTSIDE_DHAKA_FEE_POISHA: int = 12000
    # The commission on the goods of every new order: 1000 = 10 percent (app/core/commission.py).
    COMMISSION_RATE_BPS: int = Field(default=1000, ge=0, le=10_000)
    # false at launch: one rate for every shop, no paid plans, and no shop or plan rate can be set
    # or used. What is stored about them is kept.
    PLANS_ENABLED: bool = False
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

    # Monitoring (docs/monitoring.md). A monitoring program reads /metrics and /health/deep with
    # "Authorization: Bearer <METRICS_TOKEN>". Empty: only a logged in admin can.
    METRICS_TOKEN: str = ""
    SLOW_QUERY_MS: int = Field(default=200, ge=1)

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
    def email_from(self) -> str:
        return self.EMAIL_FROM or f"no-reply@{self.site_domain}"

    @property
    def staff_secret_key(self) -> str:
        return self.STAFF_SECRET_KEY or f"development-staff-key:{self.JWT_SECRET}"

    @property
    def admin_gate_key(self) -> str:
        if self.ADMIN_GATE_KEY:
            return self.ADMIN_GATE_KEY
        return LOCAL_GATE_KEY if self.ENV == "development" else ""

    @property
    def server_render_key(self) -> str:
        if self.SERVER_RENDER_KEY:
            return self.SERVER_RENDER_KEY
        return LOCAL_RENDER_KEY if self.ENV == "development" else ""

    def site_link(self, path: str) -> str:
        """A full public link, for example site_link("/track")."""
        return f"{self.SITE_URL.rstrip('/')}/{path.lstrip('/')}"

    def sms_http(self, fallback: bool = False) -> HttpSmsConfig:
        """The settings of one HTTP SMS gateway."""
        prefix = "SMS_FALLBACK_" if fallback else "SMS_"

        def value(name: str, default: str = "") -> str:
            return str(getattr(self, prefix + name)).strip() or default

        return HttpSmsConfig(
            url=value("HTTP_URL"),
            method=value("HTTP_METHOD", "POST").upper(),
            auth_style=value("HTTP_AUTH_STYLE", "body").lower(),
            body_format=value("HTTP_BODY_FORMAT", "form").lower(),
            field_api_key=value("FIELD_API_KEY", "api_key"),
            field_sender=value("FIELD_SENDER", "sender_id"),
            field_to=value("FIELD_TO", "to"),
            field_message=value("FIELD_MESSAGE", "message"),
            field_reference=value("FIELD_REFERENCE"),
            extra_fields=value("EXTRA_FIELDS"),
            api_key=value("API_KEY"),
            sender_id=value("SENDER_ID"),
            username=value("USERNAME"),
            password=value("PASSWORD"),
            success_match=value("SUCCESS_MATCH"),
            message_id_field=value("MESSAGE_ID_FIELD"),
            phone_format=value("PHONE_FORMAT", "880").lower(),
            timeout_seconds=self.SMS_TIMEOUT_SECONDS,
        )

    @property
    def bkash_ready(self) -> bool:
        return all(
            (
                self.BKASH_BASE_URL,
                self.BKASH_USERNAME,
                self.BKASH_PASSWORD,
                self.BKASH_APP_KEY,
                self.BKASH_APP_SECRET,
            )
        )

    @property
    def nagad_ready(self) -> bool:
        return all(
            (
                self.NAGAD_BASE_URL,
                self.NAGAD_MERCHANT_ID,
                self.NAGAD_MERCHANT_PRIVATE_KEY,
                self.NAGAD_PG_PUBLIC_KEY,
            )
        )

    def _check_payments(self) -> None:
        if self.PAYMENT_PROVIDER not in ("fake", "live"):
            raise ValueError("PAYMENT_PROVIDER must be fake or live")
        if not self.ONLINE_PAYMENTS_ENABLED:
            return
        if self.PAYMENT_PROVIDER == "fake":
            if self.ENV == "production":
                # it would let anybody mark an order as paid
                raise ValueError("PAYMENT_PROVIDER=fake is not allowed in production")
            return
        if not (self.bkash_ready or self.nagad_ready):
            raise ValueError("fill the BKASH_* or the NAGAD_* settings to turn online payments on")
        if self.ENV != "development":
            for ready, url in (
                (self.bkash_ready, self.BKASH_BASE_URL),
                (self.nagad_ready, self.NAGAD_BASE_URL),
            ):
                if ready and not url.startswith("https://"):
                    raise ValueError("payment addresses must use https outside development")

    def _check_sms(self) -> None:
        if self.SMS_PROVIDER not in ("fake", "http"):
            raise ValueError("SMS_PROVIDER must be fake or http")
        if self.SMS_FALLBACK_PROVIDER not in ("", "fake", "http_fallback"):
            raise ValueError("SMS_FALLBACK_PROVIDER must be empty or http_fallback")
        if self.ENV == "production" and self.SMS_PROVIDER == "fake":
            raise ValueError("SMS_PROVIDER=fake is not allowed in production")
        if self.ENV != "development" and self.SMS_FALLBACK_PROVIDER == "fake":
            # it would swallow every text and report success
            raise ValueError("SMS_FALLBACK_PROVIDER=fake is only allowed in development")
        for used, fallback in (
            (self.SMS_PROVIDER == "http", False),
            (self.SMS_FALLBACK_PROVIDER == "http_fallback", True),
        ):
            if not used:
                continue
            config = self.sms_http(fallback)
            problems = config.problems()
            if self.ENV != "development" and not config.url.startswith("https://"):
                problems.append("HTTP_URL must use https outside development")
            if problems:
                name = "SMS_FALLBACK_*" if fallback else "SMS_*"
                raise ValueError(f"{name} settings: {'; '.join(problems)}")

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
            if self.ADMIN_GATE_KEY == LOCAL_GATE_KEY or len(self.ADMIN_GATE_KEY) < 32:
                raise ValueError("ADMIN_GATE_KEY must be a long random value (32 or more)")
            if len(self.STAFF_SECRET_KEY) < 32:
                raise ValueError("STAFF_SECRET_KEY must be a long random value (32 or more)")
            if not self.COOKIE_SECURE:
                raise ValueError("COOKIE_SECURE must be true outside development")
            if not self.CSRF_ENABLED:
                raise ValueError("CSRF_ENABLED must be true outside development")
            if "*" in self.CORS_ORIGINS:
                raise ValueError("CORS_ORIGINS must name the Freya addresses, never *")
        if self.METRICS_TOKEN and len(self.METRICS_TOKEN) < 32:
            raise ValueError("METRICS_TOKEN must be a long random value (32 or more) or empty")
        self._check_sms()
        self._check_payments()
        if self.ENV == "production" and self.STORAGE_BACKEND != "s3":
            raise ValueError("STORAGE_BACKEND must be s3 in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

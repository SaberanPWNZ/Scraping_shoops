from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    APP_NAME: str = "Scraping Service"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = "your-secret-key-change-in-production"
    SECRET_KEY_MIN_LENGTH: int = 32
    SECRET_KEY_DENYLIST: str = "REPLACE_WITH_STRONG_KEY_run_openssl_rand_hex_32"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    API_V1_PREFIX: str = "/api/v1"

    POSTGRES_SERVER: str = "localhost"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "scraping"
    POSTGRES_PORT: int = 5432

    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""

    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_ADMIN_IDS: str = ""
    TELEGRAM_CHAT_ID: str = ""
    TELEGRAM_DIGEST_MINUTES: int = Field(default=15, ge=0, le=60)
    TELEGRAM_DIGEST_MAX_ENTRIES: int = 5000
    TIMEZONE: str = "Europe/Kyiv"
    RRP_WEEKLY_REPORT_DAY: str = "mon"
    RRP_WEEKLY_REPORT_HOUR: int = Field(default=9, ge=0, le=23)
    FESTIVE_THEME: str = "auto"
    FESTIVE_CARD_FONT: str = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3002"

    SENTRY_DSN: str = ""
    SENTRY_ENVIRONMENT: str = "production"
    SENTRY_RELEASE: str = ""
    SENTRY_TRACES_SAMPLE_RATE: float = Field(default=0.0, ge=0, le=1)

    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "/app/logs/app.log"

    SCRAPING_TIMEOUT: int = 30
    SCRAPING_MAX_RETRIES: int = 3
    SCRAPING_USER_AGENT: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

    PRICE_SANITY_MAX_RATIO: float = 5.0
    PRICE_MAX_VALUE: float = 5_000_000
    PRICE_CONFIRM_TTL: int = 3 * 60 * 60
    PRICE_HISTORY_HEARTBEAT_HOURS: int = 24
    PRICE_HISTORY_RETENTION_DAYS: int = 400
    AUDIT_LOG_RETENTION_DAYS: int = 0
    PRICE_EVIDENCE_RETENTION_DAYS: int = 400
    PRICE_EVIDENCE_MAX_KB: int = 2048

    ITEMS_MAX_PAGE_SIZE: int = 1000

    LINK_FAILURE_ALERT_THRESHOLD: int = 3
    LINK_STALE_HOURS: int = 6

    SCRAPE_DOMAIN_MIN_INTERVAL: float = 3.0
    SCRAPE_DOMAIN_JITTER: float = 2.0
    SCRAPE_DOMAIN_MAX_WAIT: int = 120
    SCRAPE_DOMAIN_INTERVALS: str = ""
    SCRAPE_SPREAD_SECONDS: int = 45 * 60
    SCRAPE_STABLE_AFTER_DAYS: int = Field(default=7, ge=1)
    SCRAPE_STABLE_INTERVAL_HOURS: int = Field(default=3, ge=0)
    SCRAPE_BLOCK_MAX_FACTOR: float = 8.0
    SCRAPE_BLOCK_PENALTY_TTL: int = 60 * 60
    SCRAPE_PROGRESS_POLL_SECONDS: float = 2.0
    SCRAPE_PROGRESS_KEEPALIVE_SECONDS: float = 15.0
    SCRAPE_PROGRESS_IDLE_SECONDS: float = 30.0
    SCRAPE_PROGRESS_STALL_SECONDS: float = 15 * 60
    REFRESH_SKIP_ALERT_AFTER: int = 3
    REFRESH_MAX_RUN_SECONDS: int = 90 * 60
    STALE_TASK_MINUTES: int = 60
    LINK_NOT_FOUND_DISABLE_AFTER: int = 2
    AVAILABILITY_CONFIRM_SCRAPES: int = 2

    LOGIN_MAX_FAILURES_PER_ACCOUNT: int = 5
    LOGIN_MAX_FAILURES_PER_IP: int = 20
    LOGIN_LOCKOUT_SECONDS: int = 15 * 60

    SHOP_ALERT_MIN_LINKS: int = 3
    SHOP_ALERT_RATIO: float = 0.5
    SCRAPE_QUALITY_MIN_LINKS: int = 2
    SCRAPE_QUALITY_UNKNOWN_RATIO: float = 0.1
    SCRAPE_QUALITY_FALLBACK_RATIO: float = 0.1
    SCRAPE_QUALITY_SHARED_PRICE_ITEMS: int = 3
    SCRAPE_QUALITY_SHARED_PRICE_RRP_SPREAD: float = 3.0
    SCRAPE_QUALITY_RRP_RANGE_LOW: float = 0.5
    SCRAPE_QUALITY_RRP_RANGE_HIGH: float = 1.5
    SCRAPE_QUALITY_RRP_OUTLIER_RATIO: float = 0.2
    SCRAPE_CANARY_URLS: str = ""
    SHOP_PARSER_ALERT_RATIO: float = 0.5
    SHOP_PARSER_ALERT_COOLDOWN_HOURS: int = 12
    SHOP_PARSER_RECOVERY_QUIET_HOURS: int = 24
    SCRAPE_SAMPLES_PER_SHOP: int = 3
    SCRAPE_SAMPLE_INTERVAL_MINUTES: int = 60
    SCRAPE_SAMPLE_MAX_KB: int = 2048

    CATALOG_FETCH_TIMEOUT: int = 30
    CATALOG_MISSING_MAX_RATIO: float = 0.5
    CATALOG_MISSING_MIN_ITEMS: int = 5
    CATALOG_UPLOAD_MAX_MB: int = 10
    CATALOG_UPLOAD_MAX_UNPACKED_MB: int = 100
    CATALOG_UPLOAD_MAX_ROWS: int = 20000

    GOOGLE_SHEET_ID: str = ""
    GOOGLE_SHEET_NAME: str = ""
    GOOGLE_SHEET_NAMES: str = ""
    GOOGLE_SHEET_GIDS: str = ""

    @model_validator(mode="after")
    def _stable_links_stay_fresh(self):
        # The refresh runs hourly, so a stable link can wait up to one interval plus an hour.
        hours = self.SCRAPE_STABLE_INTERVAL_HOURS
        if hours and hours + 1 >= self.LINK_STALE_HOURS:
            raise ValueError("SCRAPE_STABLE_INTERVAL_HOURS + 1 must stay under LINK_STALE_HOURS")
        return self

    def insecure_settings(self) -> list[str]:
        problems = []
        key = self.SECRET_KEY
        denylist = {k.strip() for k in self.SECRET_KEY_DENYLIST.split(",") if k.strip()}
        if key == type(self).model_fields["SECRET_KEY"].default or key in denylist:
            problems.append("SECRET_KEY is a placeholder")
        elif len(key) < self.SECRET_KEY_MIN_LENGTH:
            problems.append(f"SECRET_KEY is shorter than {self.SECRET_KEY_MIN_LENGTH} characters")
        return problems

    def ensure_secure(self) -> None:
        problems = self.insecure_settings()
        if problems and not self.DEBUG:
            raise RuntimeError(
                "Insecure configuration: "
                + "; ".join(problems)
                + ". Generate a key with `openssl rand -hex 32`."
            )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def telegram_admin_ids_list(self) -> list[int]:
        raw = self.TELEGRAM_ADMIN_IDS.strip().strip("[]")
        if not raw:
            return []
        return [int(i.strip()) for i in raw.split(",") if i.strip()]

    @property
    def scrape_domain_intervals(self) -> dict[str, float]:
        result: dict[str, float] = {}
        for pair in self.SCRAPE_DOMAIN_INTERVALS.split(","):
            domain, sep, value = pair.partition("=")
            if not sep:
                continue
            try:
                result[domain.strip().lower()] = float(value)
            except ValueError:
                continue
        return result

    @property
    def scrape_canary_urls(self) -> list[str]:
        return [u.strip() for u in self.SCRAPE_CANARY_URLS.split(",") if u.strip()]

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def SYNC_DATABASE_URL(self) -> str:
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


settings = Settings()

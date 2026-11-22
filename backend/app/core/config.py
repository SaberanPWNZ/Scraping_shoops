from typing import Dict, List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True, extra="ignore")

    APP_NAME: str = "Scraping Service"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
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
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3002"

    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "/app/logs/app.log"

    SCRAPING_TIMEOUT: int = 30
    SCRAPING_MAX_RETRIES: int = 3
    SCRAPING_USER_AGENT: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

    PRICE_SANITY_MAX_RATIO: float = 5.0
    PRICE_MAX_VALUE: float = 5_000_000
    PRICE_CONFIRM_TTL: int = 3 * 60 * 60

    LINK_FAILURE_ALERT_THRESHOLD: int = 3
    LINK_STALE_HOURS: int = 6

    SCRAPE_DOMAIN_MIN_INTERVAL: float = 3.0
    SCRAPE_DOMAIN_JITTER: float = 2.0
    SCRAPE_DOMAIN_MAX_WAIT: int = 120
    SCRAPE_DOMAIN_INTERVALS: str = ""
    SCRAPE_SPREAD_SECONDS: int = 45 * 60
    SCRAPE_BLOCK_MAX_FACTOR: float = 8.0
    SCRAPE_BLOCK_PENALTY_TTL: int = 60 * 60
    LINK_NOT_FOUND_DISABLE_AFTER: int = 2

    SHOP_ALERT_MIN_LINKS: int = 3
    SHOP_ALERT_RATIO: float = 0.5
    SCRAPE_CANARY_URLS: str = ""

    GOOGLE_SHEET_ID: str = ""
    GOOGLE_SHEET_NAME: str = ""
    GOOGLE_SHEET_NAMES: str = ""
    GOOGLE_SHEET_GIDS: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def telegram_admin_ids_list(self) -> List[int]:
        raw = self.TELEGRAM_ADMIN_IDS.strip().strip("[]")
        if not raw:
            return []
        return [int(i.strip()) for i in raw.split(",") if i.strip()]

    @property
    def scrape_domain_intervals(self) -> Dict[str, float]:
        result: Dict[str, float] = {}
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
    def scrape_canary_urls(self) -> List[str]:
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

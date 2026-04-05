from typing import List
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    CONFIG =  ConfigDict = {
        "env_file": ".env",
        "case_sensitive": True,
        "extra": "ignore",}
    
    APP_NAME: str = CONFIG.get("APP_NAME", "Scraping Service")
    APP_VERSION: str = CONFIG.get("APP_VERSION", "1.0.0")
    DEBUG: bool = CONFIG.get("DEBUG", False)
    SECRET_KEY: str = CONFIG.get("SECRET_KEY", "your-secret-key-change-in-production")
    ALGORITHM: str = CONFIG.get("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = CONFIG.get("ACCESS_TOKEN_EXPIRE_MINUTES", 60 * 24 * 7)
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    API_V1_PREFIX: str = "/api/v1"
    
    POSTGRES_SERVER: str = CONFIG.get("POSTGRES_SERVER", "localhost")
    POSTGRES_USER: str = CONFIG.get("POSTGRES_USER", "postgres")
    POSTGRES_PASSWORD: str = CONFIG.get("POSTGRES_PASSWORD", "postgres")
    POSTGRES_DB: str = CONFIG.get("POSTGRES_DB", "scraping")
    POSTGRES_PORT: int = CONFIG.get("POSTGRES_PORT", 5432)
    
    REDIS_HOST: str = CONFIG.get("REDIS_HOST", "localhost")
    REDIS_PORT: int = CONFIG.get("REDIS_PORT", 6379)
    
    CELERY_BROKER_URL: str = CONFIG.get("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND: str = CONFIG.get("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    
    TELEGRAM_BOT_TOKEN: str = CONFIG.get("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_ADMIN_IDS: List[int] = CONFIG.get("TELEGRAM_ADMIN_IDS", [])
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]
    
    SCRAPING_TIMEOUT: int = 30
    SCRAPING_MAX_RETRIES: int = 3
    SCRAPING_USER_AGENT: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    
    @property
    def DATABASE_URL(self) -> str:
        return f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
    
    @property
    def SYNC_DATABASE_URL(self) -> str:
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"


settings = Settings()

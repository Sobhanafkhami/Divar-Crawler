"""Application settings loaded cleanly from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Central configuration for FastAPI, PostgreSQL, crawler guardrails, and quality thresholds."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "Divar Real Estate Data Collector"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = False

    # PostgreSQL / Database
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5433
    POSTGRES_DB: str = "homescope_divar"
    POSTGRES_USER: str = "homescope"
    POSTGRES_PASSWORD: str = "homescope_dev_pg16"

    DATABASE_URL: str = (
        "postgresql+asyncpg://homescope:homescope_dev_pg16@localhost:5433/homescope_divar"
    )
    DATABASE_URL_SYNC: str = (
        "postgresql+psycopg://homescope:homescope_dev_pg16@localhost:5433/homescope_divar"
    )

    # API Server & Security
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    API_KEY: str = ""
    CORS_ORIGINS: List[str] = Field(
        default_factory=lambda: ["http://127.0.0.1:8000", "http://localhost:8000"]
    )

    # Exports
    EXPORT_DIR: str = str(PROJECT_ROOT / "exports")

    # Crawler Compliance & Rate Limiting
    CRAWLER_USER_AGENT: str = (
        "HomeScopeAI-ResearchCollector/1.0 (+https://github.com/Sobhanafkhami/Divar-Crawler; polite-public-ssr)"
    )
    CRAWLER_MIN_DELAY_SEC: float = 2.5
    CRAWLER_DEFAULT_DELAY_SEC: float = 3.5
    CRAWLER_MAX_PAGES_DEFAULT: int = 5
    CRAWLER_DEFAULT_LIMIT: int = 50
    CRAWLER_REQUEST_TIMEOUT_SEC: float = 20.0
    CRAWLER_MAX_RETRIES: int = 2
    CRAWLER_RESPECT_ROBOTS: bool = True
    CRAWLER_INCREMENTAL_SEEN_THRESHOLD: int = 10

    # 24/7 Auto-Scheduler
    SCHEDULER_TICK_INTERVAL_SEC: float = 20.0
    SCHEDULER_MIN_INTERVAL_MINUTES: int = 10

    # Authenticated Divar Contact Lookup Guardrails (strictly capped & rate-limited)
    DIVAR_CONTACT_MIN_DELAY_SEC: float = 4.0
    DIVAR_CONTACT_DEFAULT_DELAY_SEC: float = 5.0
    DIVAR_CONTACT_MAX_PER_JOB: int = 25
    DIVAR_CONTACT_DEFAULT_PER_JOB: int = 10
    DIVAR_CONTACT_DAILY_QUOTA_DEFAULT: int = 25
    DIVAR_CONTACT_DAILY_QUOTA_MAX: int = 50

    # Data Quality & Outlier Thresholds (Tehran residential sales, Toman)
    MIN_VALID_AREA_SQM: float = 15.0
    MAX_VALID_AREA_SQM: float = 2000.0
    MIN_VALID_PRICE_TOMAN: int = 300_000_000
    MAX_VALID_PRICE_TOMAN: int = 1_000_000_000_000
    MIN_PRICE_PER_SQM_TOMAN: int = 15_000_000
    MAX_PRICE_PER_SQM_TOMAN: int = 1_500_000_000
    MIN_VALID_CONSTRUCTION_YEAR: int = 1300
    MAX_VALID_CONSTRUCTION_YEAR: int = 1410
    IQR_MULTIPLIER: float = 3.0

    @field_validator("CRAWLER_MIN_DELAY_SEC")
    @classmethod
    def enforce_hard_min_delay(cls, v: float) -> float:
        """Never allow configuring a minimum delay below 2.5 seconds."""
        return max(2.5, float(v))

    @field_validator("CRAWLER_DEFAULT_DELAY_SEC")
    @classmethod
    def enforce_default_delay(cls, v: float) -> float:
        """Ensure default delay never drops below 2.5 seconds."""
        return max(2.5, float(v))

    @field_validator("SCHEDULER_TICK_INTERVAL_SEC")
    @classmethod
    def enforce_min_tick_interval(cls, v: float) -> float:
        """Keep scheduler polling gentle on the database."""
        return max(5.0, float(v))

    @field_validator("SCHEDULER_MIN_INTERVAL_MINUTES")
    @classmethod
    def enforce_min_schedule_interval(cls, v: int) -> int:
        """Enforce a hard minimum floor of 10 minutes between scheduled crawls."""
        return max(10, int(v))

    @field_validator("DIVAR_CONTACT_MIN_DELAY_SEC")
    @classmethod
    def enforce_contact_min_delay(cls, v: float) -> float:
        """Never allow contact lookup delay below 4.0 seconds."""
        return max(4.0, float(v))

    @field_validator("DIVAR_CONTACT_MAX_PER_JOB")
    @classmethod
    def enforce_contact_max_per_job(cls, v: int) -> int:
        """Hard safety ceiling on phone lookups per crawl job."""
        return max(1, min(25, int(v)))

    @field_validator("DIVAR_CONTACT_DAILY_QUOTA_MAX")
    @classmethod
    def enforce_contact_daily_quota_max(cls, v: int) -> int:
        """Hard safety ceiling on daily phone lookups per Divar account."""
        return max(1, min(50, int(v)))

    def quality_thresholds_dict(self) -> dict[str, float | int]:
        """Return active quality thresholds for persistence in DataQualityReport."""
        return {
            "min_valid_area_sqm": self.MIN_VALID_AREA_SQM,
            "max_valid_area_sqm": self.MAX_VALID_AREA_SQM,
            "min_valid_price_toman": self.MIN_VALID_PRICE_TOMAN,
            "max_valid_price_toman": self.MAX_VALID_PRICE_TOMAN,
            "min_price_per_sqm_toman": self.MIN_PRICE_PER_SQM_TOMAN,
            "max_price_per_sqm_toman": self.MAX_PRICE_PER_SQM_TOMAN,
            "min_valid_construction_year": self.MIN_VALID_CONSTRUCTION_YEAR,
            "max_valid_construction_year": self.MAX_VALID_CONSTRUCTION_YEAR,
            "iqr_multiplier": self.IQR_MULTIPLIER,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from typing import List
from zoneinfo import ZoneInfo

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "WealthPulse"
    APP_ENV: str = "development"
    DEBUG: bool = True
    ALLOW_REGISTRATION: bool = True
    DEFAULT_CURRENCY: str = "INR"
    DEFAULT_TIMEZONE: str = "Asia/Kolkata"

    SECRET_KEY: str = "dev-insecure-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    DATABASE_URL: str = "postgresql+asyncpg://wealthpulse:wealthpulse_secret_change_me@localhost:5432/wealthpulse_db"
    DATABASE_URL_SYNC: str = "postgresql+psycopg2://wealthpulse:wealthpulse_secret_change_me@localhost:5432/wealthpulse_db"

    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "capacitor://localhost",
        "http://localhost",
    ]

    STOCK_DATA_PROVIDER: str = "manual"
    STOCK_API_KEY: str = ""
    STOCK_API_BASE_URL: str = ""
    MARKET_DATA_CACHE_TTL_SECONDS: int = 900

    AMFI_NAV_URL: str = "https://www.amfiindia.com/spages/NAVAll.txt"
    AMFI_CACHE_TTL_SECONDS: int = 3600

    BACKUP_DIR: str = "./backups"
    BACKUP_RETENTION_DAYS: int = 30

    @model_validator(mode="after")
    def require_production_secret(self):
        if self.APP_ENV.lower() == "production" and (
            self.DEBUG
            or len(self.SECRET_KEY) < 32
            or self.SECRET_KEY == "dev-insecure-secret-key-change-in-production"
            or self.SECRET_KEY.startswith("change-this")
        ):
            raise ValueError("Production requires DEBUG=false and a unique SECRET_KEY of at least 32 characters")
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


IST = ZoneInfo("Asia/Kolkata")
ZERO = Decimal("0.00")


def to_decimal(value: Decimal | int | float | str | None, places: str = "0.01") -> Decimal:
    """Convert numeric input to quantized Decimal without floating-point drift."""
    if value is None:
        return Decimal("0").quantize(Decimal(places), rounding=ROUND_HALF_UP)
    return Decimal(str(value)).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def get_indian_fy(d: date | datetime) -> str:
    """Return Indian Financial Year string e.g. '2026-27' (April to March)."""
    dt = d.date() if isinstance(d, datetime) else d
    start_year = dt.year if dt.month >= 4 else dt.year - 1
    end_year_short = str(start_year + 1)[-2:]
    return f"{start_year}-{end_year_short}"


def get_fy_bounds(fy: str) -> tuple[date, date]:
    """Return (start_date, end_date) for an Indian FY string like '2026-27'."""
    start_year = int(fy.split("-")[0])
    return date(start_year, 4, 1), date(start_year + 1, 3, 31)


"""Application configuration via environment variables."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./webgate.db"
    SECRET_KEY: str = "change-me-in-production"

    # Credit pricing
    CREDIT_COST_PER_PAGE: int = 10
    CREDIT_PRICE_USD: float = 0.001  # $0.001 per credit → $0.01 per page fetch

    # Revenue split
    REVENUE_SHARE_PUBLISHER: float = 0.60  # 60% to website owner
    REVENUE_SHARE_PLATFORM: float = 0.40  # 40% to platform

    # Detection thresholds
    DETECTION_THRESHOLD_SUSPECTED: float = 0.4
    DETECTION_THRESHOLD_CONFIRMED: float = 0.7

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()

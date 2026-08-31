from functools import lru_cache
from os import getenv

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    database_url: str = Field(default_factory=lambda: getenv("DATABASE_URL", "sqlite:///./paytrix.db"))
    payment_mode: str = Field(default_factory=lambda: getenv("PAYMENT_MODE", "MOCK").upper())
    razorpay_key_id: str | None = Field(default_factory=lambda: getenv("RAZORPAY_KEY_ID") or None)
    razorpay_key_secret: str | None = Field(default_factory=lambda: getenv("RAZORPAY_KEY_SECRET") or None)
    version: str = "0.1.0"

    @field_validator("payment_mode")
    @classmethod
    def test_or_mock_only(cls, value: str) -> str:
        if value not in {"MOCK", "TEST"}:
            raise ValueError("PAYMENT_MODE must be MOCK or TEST; live payments are unsupported")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

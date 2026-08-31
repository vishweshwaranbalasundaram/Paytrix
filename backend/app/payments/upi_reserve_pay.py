"""Paytrix UPI Reserve consent simulator for MOCK/TEST demos, not an NPCI live integration."""
from datetime import datetime, timezone
from secrets import token_urlsafe
from pydantic import BaseModel, ConfigDict, Field


class UPIReserveConsent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    user_vpa: str = Field(pattern=r"^[^@\s]+@[^@\s]+$")
    max_mandate_paise: int = Field(gt=0)
    merchant_allowlist: list[str] = Field(min_length=1)
    expiry_timestamp: datetime


class UPIReservePayAdapter:
    def __init__(self, gateway):
        self.gateway = gateway
        self._consents: dict[str, UPIReserveConsent] = {}

    def issue_consent_mandate(self, consent: UPIReserveConsent) -> str:
        if consent.expiry_timestamp <= datetime.now(timezone.utc):
            raise ValueError("Consent expiry must be in the future")
        token = "upi_res_v1_" + token_urlsafe(24)
        self._consents[token] = consent
        return token

    def execute_reserve_debit(self, token: str, merchant_id: str, amount_paise: int, idempotency_key: str) -> dict:
        consent = self._consents.get(token)
        if not consent or consent.expiry_timestamp <= datetime.now(timezone.utc):
            raise PermissionError("UPI reserve consent is missing or expired")
        if amount_paise <= 0 or amount_paise > consent.max_mandate_paise:
            raise PermissionError("Amount exceeds approved UPI reserve mandate")
        if merchant_id not in consent.merchant_allowlist:
            raise PermissionError("Merchant is outside approved UPI reserve mandate")
        return self.gateway.create_payment(amount_paise, idempotency_key)

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class StrictModel(BaseModel): model_config = ConfigDict(extra="forbid")
class PurchaseItem(StrictModel):
    product_id: str = Field(pattern=r"^[A-Za-z0-9_-]{2,40}$")
    quantity: int = Field(gt=0, le=100)
class PurchaseProposalRequest(PurchaseItem):
    session_id: str = Field(min_length=1, max_length=80)
    reason_codes: list[str] = Field(default_factory=list, max_length=8)
    claimed_amount_paise: int | None = Field(default=None, ge=0)
class PriceBreakdown(StrictModel):
    subtotal_paise: int; discount_paise: int; tax_paise: int; shipping_paise: int; total_paise: int; currency: Literal["INR"] = "INR"
class AuthorizationRequest(StrictModel): proposal_id: str = Field(min_length=1, max_length=36)
class AuthorizationResult(StrictModel):
    authorization_id: str; proposal_id: str; amount_paise: int; currency: Literal["INR"]; state: str; expires_at: datetime
class ExecuteRequest(StrictModel):
    authorization_id: str = Field(min_length=1, max_length=36)
    idempotency_key: str = Field(pattern=r"^paytrix:[A-Za-z0-9_-]{1,80}:[A-Za-z0-9_-]{1,80}$")
class TransactionResponse(StrictModel):
    transaction_id: str; trace_id: str; state: str; amount_paise: int; gateway_payment_id: str | None = None; idempotent_replay: bool = False
class PolicyUpdate(StrictModel):
    max_per_transaction_paise: int = Field(ge=1); max_per_day_paise: int = Field(ge=1); max_per_session_paise: int = Field(ge=1)
    max_price_change_percent: int = Field(ge=0, le=100); require_confirmation_above_paise: int = Field(ge=0)
    allowed_merchants: list[str] = Field(default_factory=list); allowed_categories: list[str] = Field(default_factory=list); max_quantity: int = Field(ge=1, le=100)
class MCPToolRequest(StrictModel): tool_name: str = Field(pattern=r"^[a-z_]{3,50}$"); request_id: str; trace_id: str; arguments: dict
class AuditEventResponse(StrictModel): sequence: int; event_type: str; payload: dict; previous_hash: str; event_hash: str

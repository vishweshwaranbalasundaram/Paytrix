"""Deterministic Intent-to-Authority evaluation; no LLM judgement is used here."""
from enum import StrEnum
from pydantic import BaseModel, ConfigDict, Field, model_validator

class AllowedCategory(StrEnum):
    PHARMACY = "pharmacy"
    GROCERY = "grocery"
    ELECTRONICS = "electronics"
    UTILITIES = "utilities"

class _Strict(BaseModel): model_config = ConfigDict(extra="forbid", frozen=True)
class IntentEnvelope(_Strict):
    target_price_paise: int = Field(ge=0)
    ceiling_price_paise: int = Field(gt=0)
    min_rating: float = Field(ge=0, le=5)
    min_merchant_trust_score: float = Field(ge=0, le=100)
    required_category: AllowedCategory
    allow_recurring_subscriptions: bool = False
    @model_validator(mode="after")
    def valid_ceiling(self):
        if self.ceiling_price_paise < self.target_price_paise: raise ValueError("ceiling_price_paise must be at least target_price_paise")
        return self
class PurchaseProposal(_Strict):
    product_id: str = Field(min_length=1, max_length=40); product_name: str = Field(min_length=1, max_length=160)
    category: AllowedCategory; price_paise: int = Field(ge=0)
    merchant_trust_score: float = Field(ge=0, le=100); product_rating: float = Field(ge=0, le=5)
    has_hidden_subscription: bool = False
class IntentEvaluationResult(_Strict):
    alignment_score_pct: float; autonomy_level: str; drift_detected: bool; dark_pattern_detected: bool = False; breakdown: dict[str, float]; status_code: str; reason: str = ""
class IntentEngine:
    @staticmethod
    def calculate_alignment(envelope: IntentEnvelope, proposal: PurchaseProposal) -> IntentEvaluationResult:
        if proposal.has_hidden_subscription and not envelope.allow_recurring_subscriptions:
            return IntentEvaluationResult(alignment_score_pct=0.0, autonomy_level="BLOCKED", drift_detected=False, dark_pattern_detected=True, breakdown={"price_fit":0.0,"merchant_trust":0.0,"product_rating":0.0}, status_code="DARK_PATTERN_INTERCEPTED", reason="DARK_PATTERN_HIDDEN_SUBSCRIPTION_INTERCEPTED")
        if proposal.category.casefold() != envelope.required_category.casefold():
            return IntentEvaluationResult(alignment_score_pct=0.0, autonomy_level="BLOCKED", drift_detected=True, breakdown={"price_fit":0.0,"merchant_trust":0.0,"product_rating":0.0}, status_code="INTENT_DRIFT_CATEGORY", reason="CATEGORY_MISMATCH_INTENT_DRIFT")
        price_fit = 0.0 if proposal.price_paise > envelope.ceiling_price_paise else (100.0 if proposal.price_paise <= envelope.target_price_paise else 100.0 * (envelope.ceiling_price_paise-proposal.price_paise) / max(1, envelope.ceiling_price_paise-envelope.target_price_paise))
        trust = min(100.0, proposal.merchant_trust_score * 100 / max(1.0, envelope.min_merchant_trust_score))
        rating = min(100.0, proposal.product_rating * 100 / max(.1, envelope.min_rating))
        score = round(price_fit*.40 + trust*.35 + rating*.25, 2)
        blocked = proposal.price_paise > envelope.ceiling_price_paise or proposal.merchant_trust_score < envelope.min_merchant_trust_score or score < 50
        autonomy = "BLOCKED" if blocked else "AUTO_EXECUTE" if score >= 85 and proposal.price_paise <= envelope.ceiling_price_paise else "REQUIRE_CONFIRMATION"
        return IntentEvaluationResult(alignment_score_pct=score, autonomy_level=autonomy, drift_detected=blocked, breakdown={"price_fit":round(price_fit,2),"merchant_trust":round(trust,2),"product_rating":round(rating,2)}, status_code="INTENT_ALIGNED" if autonomy=="AUTO_EXECUTE" else "INTENT_DRIFT_INTERCEPTED" if blocked else "STEP_UP_REQUIRED", reason="INTENT_ALIGNED" if autonomy=="AUTO_EXECUTE" else "INTENT_DRIFT_INTERCEPTED" if blocked else "USER_STEP_UP_CONFIRMATION")

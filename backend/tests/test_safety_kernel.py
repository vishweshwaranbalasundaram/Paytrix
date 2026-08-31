from unittest.mock import MagicMock

from app.policies.intent_engine import IntentEngine, IntentEnvelope, PurchaseProposal
from app.core.prne import generate_prne, verify_prne
from app.policies.price_sentinel import PriceScalpingSentinel
from app.policies.sandbox import ThreatCaptureAuditor
from app.policies.velocity_governor import MultiAgentVelocityGovernor
from app.services.checkout_service import CheckoutService


def test_dark_pattern_subscription_blocks_execution() -> None:
    envelope = IntentEnvelope(target_price_paise=150_000, ceiling_price_paise=160_000, min_rating=4.0, min_merchant_trust_score=80.0, required_category="pharmacy")
    proposal = PurchaseProposal(product_id="MED_101", product_name="Diabetes Care Pack", category="pharmacy", price_paise=145_000, merchant_trust_score=90.0, product_rating=4.5, has_hidden_subscription=True)

    result = IntentEngine.calculate_alignment(envelope, proposal)

    assert result.autonomy_level == "BLOCKED"
    assert result.dark_pattern_detected is True
    assert result.alignment_score_pct == 0.0


def test_intent_drift_blocks_execution() -> None:
    envelope = IntentEnvelope(target_price_paise=3_000_000, ceiling_price_paise=3_500_000, min_rating=4.2, min_merchant_trust_score=80.0, required_category="electronics")
    proposal = PurchaseProposal(product_id="GRO_999", product_name="Cheap Grocery Add-on", category="grocery", price_paise=3_499_900, merchant_trust_score=30.0, product_rating=2.1)

    result = IntentEngine.calculate_alignment(envelope, proposal)

    assert result.autonomy_level == "BLOCKED"
    assert result.drift_detected is True
    assert result.alignment_score_pct < 50.0


def test_gateway_isolation_on_blocked_intent() -> None:
    gateway = MagicMock()
    blocked_result = IntentEngine.calculate_alignment(
        IntentEnvelope(target_price_paise=100_000, ceiling_price_paise=120_000, min_rating=4.0, min_merchant_trust_score=80.0, required_category="pharmacy"),
        PurchaseProposal(product_id="GRO_404", product_name="Untrusted add-on", category="grocery", price_paise=110_000, merchant_trust_score=10.0, product_rating=1.0),
    )

    if blocked_result.autonomy_level != "BLOCKED":
        gateway.create_payment(100_000, "paytrix:test:blocked")

    gateway.create_payment.assert_not_called()


def test_proof_of_non_execution_generation_and_verification(monkeypatch) -> None:
    monkeypatch.setenv("PAYTRIX_PRNE_SECRET", "test_secret_key_12345")
    receipt = generate_prne("tr_test_987654321", "DARK_PATTERN_HIDDEN_SUBSCRIPTION_INTERCEPTED", 145_000)

    assert receipt["gateway_called"] is False
    assert str(receipt["proof_of_non_execution"]).startswith("HMAC-SHA256:")
    assert verify_prne(receipt) is True


def test_price_scalping_sentinel_blocks_markup(monkeypatch) -> None:
    monkeypatch.setenv("PAYTRIX_PRNE_SECRET", "test_secret")
    allowed, markup = PriceScalpingSentinel.verify_fair_pricing(115_000, 100_000)
    receipt = generate_prne("tr_scalping", "PRICE_SCALPING_INTERCEPTED", 115_000)
    assert allowed is False and markup == 15.0
    assert receipt["gateway_called"] is False and verify_prne(receipt)


def test_velocity_governor_blocks_fourth_transaction(monkeypatch) -> None:
    from datetime import datetime, timezone
    monkeypatch.setenv("PAYTRIX_PRNE_SECRET", "test_secret")
    tx = type("Transaction", (), {"created_at": datetime.now(timezone.utc), "state": "COMMITTED", "amount_paise": 10_000})
    allowed, reason = MultiAgentVelocityGovernor.check_velocity_limits("user-1", 10_000, [tx(), tx(), tx()])
    receipt = generate_prne("tr_velocity", reason, 10_000)
    assert allowed is False and reason == "VELOCITY_CAP_EXCEEDED"
    assert receipt["gateway_called"] is False and verify_prne(receipt)


def test_threat_auditor_redacts_sensitive_keys() -> None:
    event = ThreatCaptureAuditor.record_threat_event("tr_redact", {"email":"person@example.com", "api_key":"secret", "nested":{"access_token":"abc"}, "product_id":"HP001"}, "DARK_PATTERN")
    captured = event["captured_payload"]
    assert captured["email"] == "[REDACTED]" and captured["api_key"] == "[REDACTED]"
    assert captured["nested"]["access_token"] == "[REDACTED]" and captured["product_id"] == "HP001"


def test_checkout_service_generates_prne_on_price_scalping(monkeypatch) -> None:
    monkeypatch.setenv("PAYTRIX_PRNE_SECRET", "test_secret")
    response = CheckoutService.process_checkout("usr_test_123", {"trace_id":"tr_wire_scalping_99", "proposal":{"product_id":"MED_101", "price_paise":120_000, "baseline_price_paise":100_000}}, [])
    assert response["status"] == "BLOCKED"
    assert "PRICE_SCALPING_INTERCEPTED" in response["reason"]
    assert response["razorpay_called"] is False
    assert response["proof_of_non_execution"].startswith("HMAC-SHA256:")

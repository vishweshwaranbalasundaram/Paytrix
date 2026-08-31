"""Pre-gateway guard pipeline. Successful requests must continue through SafetyKernel only."""
from uuid import uuid4
from app.audit.ledger import AuditLedger
from app.core.prne import generate_prne
from app.policies.intent_engine import IntentEngine, IntentEnvelope, PurchaseProposal
from app.policies.price_sentinel import PriceScalpingSentinel
from app.policies.sandbox import ThreatCaptureAuditor
from app.policies.velocity_governor import MultiAgentVelocityGovernor

class CheckoutService:
    @classmethod
    def process_checkout(cls, user_id: str, request_payload: dict, recent_user_transactions: list, db_session=None) -> dict:
        trace_id = request_payload.get("trace_id") or str(uuid4()); raw_proposal = request_payload.get("proposal", {}); amount = int(raw_proposal.get("price_paise", 0))
        allowed, reason = MultiAgentVelocityGovernor.check_velocity_limits(user_id, amount, recent_user_transactions)
        if not allowed: return cls._blocked(trace_id, reason, amount, request_payload, db_session)
        fair, markup = PriceScalpingSentinel.verify_fair_pricing(amount, int(raw_proposal.get("baseline_price_paise", amount)))
        if not fair: return cls._blocked(trace_id, f"PRICE_SCALPING_INTERCEPTED_MARKUP_{markup:.1f}PCT", amount, request_payload, db_session)
        result = IntentEngine.calculate_alignment(IntentEnvelope.model_validate(request_payload["intent_envelope"]), PurchaseProposal.model_validate(raw_proposal))
        if result.autonomy_level == "BLOCKED": return cls._blocked(trace_id, result.reason, amount, request_payload, db_session)
        return {"status": result.autonomy_level, "alignment_score_pct": result.alignment_score_pct, "trace_id": trace_id, "razorpay_called": False, "next_action": "AUTHORITATIVE_SAFETY_KERNEL_REQUIRED"}

    @staticmethod
    def _blocked(trace_id: str, reason: str, amount_paise: int, payload: dict, db_session=None) -> dict:
        event = ThreatCaptureAuditor.record_threat_event(trace_id, payload, reason, db_session)
        if db_session is not None:
            AuditLedger(db_session).append(trace_id, "TRANSACTION_INTERCEPTED", "SAFETY_KERNEL", "BLOCKED", amount_paise, reason)
            db_session.commit()
        receipt = generate_prne(trace_id, reason, amount_paise)
        return {"status":"BLOCKED", "reason":reason, "razorpay_called":False, "proof_of_non_execution":receipt["proof_of_non_execution"], "prne_details":receipt, "threat_event":event}

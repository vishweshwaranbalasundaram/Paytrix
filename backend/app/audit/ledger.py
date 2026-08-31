from app.services.safety import audit, verify_chain

class AuditLedger:
    """Append-only ledger facade. Hashing uses canonical event data plus prior hash."""
    def __init__(self, db): self.db = db
    def append(self, trace_id: str, event_type: str, actor: str, status: str, amount_paise: int = 0, reason: str = ""):
        audit(self.db, trace_id, event_type, {"actor": actor, "status": status, "reason": reason, "amount_paise": amount_paise})
    def verify_chain(self, trace_id: str) -> tuple[bool, str]:
        result = verify_chain(self.db, trace_id)
        return result == "VALID", "" if result == "VALID" else "AUDIT CHAIN INVALIDATED"

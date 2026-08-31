"""Redacted threat capture. Never stores raw prompts or credentials."""
import re
from app.services.safety import audit

SENSITIVE = re.compile(r"(api[_-]?key|secret|token|password|authorization|email|phone|vpa|card|cvv)", re.I)

class ThreatCaptureAuditor:
    @staticmethod
    def _redact(value):
        if isinstance(value, dict): return {k: ("[REDACTED]" if SENSITIVE.search(k) else ThreatCaptureAuditor._redact(v)) for k,v in value.items()}
        if isinstance(value, list): return [ThreatCaptureAuditor._redact(v) for v in value]
        if isinstance(value, str): return re.sub(r"(?i)(bearer\s+)?[a-z0-9_\-]{20,}", "[REDACTED]", value)
        return value
    @classmethod
    def record_threat_event(cls, trace_id: str, raw_payload: dict, threat_reason: str, db=None) -> dict:
        event = {"trace_id":trace_id, "threat_reason":threat_reason, "captured_payload":cls._redact(raw_payload), "status":"CONTAINED"}
        if db is not None: audit(db, trace_id, "THREAT_CAPTURED", {"reason":threat_reason,"status":"CONTAINED"})
        return event

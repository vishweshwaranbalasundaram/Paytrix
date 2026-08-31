"""Proof of Non-Execution receipts for blocked payment attempts."""
import hashlib
import hmac
import json
from os import getenv


def generate_prne(trace_id: str, reason: str, amount_paise: int, gateway_called: bool = False) -> dict[str, str | bool | int]:
    secret = getenv("PAYTRIX_PRNE_SECRET")
    if not secret:
        raise RuntimeError("PAYTRIX_PRNE_SECRET must be configured")
    if amount_paise < 0 or gateway_called: raise ValueError("PrNE is valid only for non-executed, non-negative payment attempts")
    payload = {"trace_id": trace_id, "status": "BLOCKED", "reason": reason, "amount_paise": amount_paise, "gateway_called": False}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    signature = hmac.new(secret.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    return {**payload, "proof_of_non_execution": "HMAC-SHA256:" + signature}


def verify_prne(receipt: dict[str, str | bool | int]) -> bool:
    signature = receipt.get("proof_of_non_execution")
    if not isinstance(signature, str) or not signature.startswith("HMAC-SHA256:"): return False
    payload = {key: receipt[key] for key in ("trace_id", "status", "reason", "amount_paise", "gateway_called")}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    secret = getenv("PAYTRIX_PRNE_SECRET")
    return bool(secret) and hmac.compare_digest(signature.removeprefix("HMAC-SHA256:"), hmac.new(secret.encode(), canonical.encode(), hashlib.sha256).hexdigest())

"""Cross-agent rolling-window spend control."""
from datetime import datetime, timedelta, timezone

class MultiAgentVelocityGovernor:
    WINDOW_MINUTES = 10
    MAX_TRANSACTIONS = 3
    MAX_WINDOW_SPEND_PAISE = 500_000

    @classmethod
    def check_velocity_limits(cls, user_id: str, proposed_amount_paise: int, recent_transactions: list) -> tuple[bool, str]:
        if not user_id or proposed_amount_paise < 0: raise ValueError("Invalid user or proposed amount")
        threshold = datetime.now(timezone.utc) - timedelta(minutes=cls.WINDOW_MINUTES)
        completed = []
        for tx in recent_transactions:
            timestamp = getattr(tx, "timestamp", getattr(tx, "created_at", None)); state = getattr(tx, "status", getattr(tx, "state", None))
            if timestamp and timestamp.tzinfo is None: timestamp = timestamp.replace(tzinfo=timezone.utc)
            if timestamp and timestamp >= threshold and state in {"COMPLETED", "COMMITTED"}: completed.append(tx)
        spent = sum(int(getattr(tx, "amount_paise", 0)) for tx in completed)
        if len(completed) >= cls.MAX_TRANSACTIONS or spent + proposed_amount_paise > cls.MAX_WINDOW_SPEND_PAISE: return False, "VELOCITY_CAP_EXCEEDED"
        return True, "VELOCITY_ALLOWED"

"""Small, testable guards for OpenRouter's account-wide free-model allowance."""
from datetime import datetime, timedelta, timezone
import json


FREE_MODEL_DAILY_MARKERS = (
    "free-models-per-day",
    "free model requests per day",
    "free_model_daily_requests",
)


def is_free_model(model):
    """Return whether a route consumes OpenRouter's shared free-model allowance."""
    value = str(model or "").strip().casefold()
    return value == "openrouter/free" or value.endswith(":free")


def is_daily_free_limit(error_payload):
    """Recognize the account-level daily free-model cap, not ordinary 429s."""
    try:
        text = json.dumps(error_payload, ensure_ascii=False, default=str).casefold()
    except (TypeError, ValueError):
        text = str(error_payload or "").casefold()
    if any(marker in text for marker in FREE_MODEL_DAILY_MARKERS):
        return True
    return "free" in text and "per day" in text and ("limit" in text or "requests" in text)


def next_utc_midnight(now=None):
    """OpenRouter's daily allowance is tracked by UTC day."""
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    current = current.astimezone(timezone.utc)
    tomorrow = current.date() + timedelta(days=1)
    return datetime.combine(tomorrow, datetime.min.time(), tzinfo=timezone.utc)


class FreeModelQuota:
    """Process-wide cooldown after an explicit free-model daily-quota response."""

    def __init__(self):
        self._blocked_until = None

    def block_until_reset(self, now=None):
        self._blocked_until = next_utc_midnight(now)
        return self._blocked_until

    def is_blocked(self, now=None):
        if self._blocked_until is None:
            return False
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        current = current.astimezone(timezone.utc)
        if current >= self._blocked_until:
            self._blocked_until = None
            return False
        return True

    def reset_at_iso(self):
        return self._blocked_until.isoformat() if self._blocked_until else None

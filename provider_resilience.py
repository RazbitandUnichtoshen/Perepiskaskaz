"""Small in-memory circuit breaker for unreliable LLM providers."""
import time

class ProviderCircuitBreaker:
    """Stop repeated calls to a failing provider, then allow one recovery probe."""
    def __init__(self, *, failure_threshold=3, cooldown_seconds=60, clock=None):
        self.failure_threshold = max(1, int(failure_threshold))
        self.cooldown_seconds = max(1.0, float(cooldown_seconds))
        self._clock = clock or time.monotonic
        self._failures = 0
        self._opened_at = None
        self._probe_in_flight = False

    @property
    def failure_count(self):
        return self._failures

    def allow_request(self):
        if self._opened_at is None:
            return True
        if self._clock() - self._opened_at < self.cooldown_seconds:
            return False
        if self._probe_in_flight:
            return False
        self._probe_in_flight = True
        return True

    def record_success(self):
        self._failures = 0
        self._opened_at = None
        self._probe_in_flight = False

    def record_failure(self):
        self._failures += 1
        if self._probe_in_flight or self._failures >= self.failure_threshold:
            self._opened_at = self._clock()
        self._probe_in_flight = False

    def abandon_probe(self):
        """Release a half-open probe when no provider request was actually sent."""
        self._probe_in_flight = False

    def snapshot(self):
        remaining = 0.0
        if self._opened_at is not None:
            remaining = max(0.0, self.cooldown_seconds - (self._clock() - self._opened_at))
        state = "open" if remaining > 0 else ("half_open" if self._opened_at is not None else "closed")
        return {"state": state, "failures": self._failures, "cooldown_remaining_seconds": round(remaining, 1)}

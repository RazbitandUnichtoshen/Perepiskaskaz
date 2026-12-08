from provider_resilience import ProviderCircuitBreaker

def test_breaker_opens_and_blocks_until_cooldown():
    now = [100.0]
    breaker = ProviderCircuitBreaker(failure_threshold=2, cooldown_seconds=30, clock=lambda: now[0])
    assert breaker.allow_request()
    breaker.record_failure()
    assert breaker.allow_request()
    breaker.record_failure()
    assert not breaker.allow_request()
    assert breaker.snapshot()["state"] == "open"
    now[0] += 31
    assert breaker.allow_request()

def test_success_closes_breaker_and_resets_failures():
    now = [0.0]
    breaker = ProviderCircuitBreaker(failure_threshold=1, cooldown_seconds=5, clock=lambda: now[0])
    breaker.record_failure()
    now[0] = 6
    assert breaker.allow_request()
    breaker.record_success()
    assert breaker.snapshot()["state"] == "closed"
    assert breaker.failure_count == 0

def test_failed_recovery_probe_reopens_cooldown():
    now = [0.0]
    breaker = ProviderCircuitBreaker(failure_threshold=1, cooldown_seconds=5, clock=lambda: now[0])
    breaker.record_failure()
    now[0] = 6
    assert breaker.allow_request()
    breaker.record_failure()
    assert not breaker.allow_request()

def test_only_one_recovery_probe_is_allowed():
    now = [0.0]
    breaker = ProviderCircuitBreaker(failure_threshold=1, cooldown_seconds=5, clock=lambda: now[0])
    breaker.record_failure()
    now[0] = 6
    assert breaker.allow_request()
    assert not breaker.allow_request()
    breaker.record_success()
    assert breaker.allow_request()

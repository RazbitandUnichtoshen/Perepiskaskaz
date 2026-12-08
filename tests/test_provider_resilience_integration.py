import asyncio
from provider_resilience import ProviderCircuitBreaker
from ai_orchestrator import ask_ai

def test_orchestrator_uses_local_reply_while_provider_circuit_is_open():
    now = [0.0]
    breaker = ProviderCircuitBreaker(failure_threshold=2, cooldown_seconds=20, clock=lambda: now[0])
    calls = {"cloud": 0, "local": 0}
    async def cloud(*args, **kwargs):
        calls["cloud"] += 1
        raise RuntimeError("provider unavailable")
    async def local(system, prompt):
        calls["local"] += 1
        return "offline reply"
    def diagnostic(*args, **kwargs):
        pass
    async def turn(cloud_fn=cloud):
        return await ask_ai("system", "hello", diagnostic=diagnostic, request_lock=asyncio.Lock(),
            local_response_async=local, ask_cloud_locked=cloud_fn, quota_is_blocked=lambda: True,
            daily_quota_notice_sent=set(), background_deferred_error=RuntimeError, provider_breaker=breaker)
    assert asyncio.run(turn()) == "offline reply"
    assert asyncio.run(turn()) == "offline reply"
    assert calls["cloud"] == 2
    assert asyncio.run(turn()) == "offline reply"
    assert calls["cloud"] == 2
    assert calls["local"] == 3
    now[0] = 21
    async def recovered(*args, **kwargs):
        calls["cloud"] += 1
        return "cloud recovered"
    assert asyncio.run(turn(recovered)) == "cloud recovered"
    assert breaker.snapshot()["state"] == "closed"

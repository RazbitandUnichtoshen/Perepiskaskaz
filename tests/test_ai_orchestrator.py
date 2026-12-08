import asyncio

from ai_orchestrator import ask_ai


class Deferred(RuntimeError):
    pass


def run(coro):
    return asyncio.run(coro)


def common(**overrides):
    values = {
        "openrouter_enabled": True,
        "diagnostic": lambda *args, **kwargs: None,
        "request_lock": asyncio.Lock(),
        "local_response_async": _local,
        "ask_cloud_locked": _cloud,
        "quota_is_blocked": lambda: True,
        "daily_quota_notice_sent": set(),
        "background_deferred_error": Deferred,
    }
    values.update(overrides)
    return values


async def _local(system, prompt):
    return "local answer"


async def _cloud(*args, **kwargs):
    return "cloud answer"


def test_user_request_uses_cloud_and_releases_queue_lock():
    options = common()
    lock = options["request_lock"]
    answer = run(ask_ai("system", "hello", **options))
    assert answer == "cloud answer"
    assert not lock.locked()


def test_background_request_defers_when_user_queue_is_busy():
    lock = asyncio.Lock()
    run(lock.acquire())
    events = []
    options = common(
        request_lock=lock,
        diagnostic=lambda name, **kwargs: events.append(name),
    )
    try:
        try:
            run(ask_ai("system", "memory update", background=True, **options))
        except Deferred:
            pass
        else:
            raise AssertionError("background task must defer while the user queue is busy")
    finally:
        lock.release()
    assert events == ["openrouter_background_deferred"]


def test_cloud_failure_uses_local_model_for_text_user_request():
    async def fail_cloud(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    events = []
    options = common(
        ask_cloud_locked=fail_cloud,
        diagnostic=lambda name, **kwargs: events.append(name),
    )
    answer = run(ask_ai("system", "hello", **options))
    assert answer == "local answer"
    assert events == ["openrouter_circuit_failure", "local_model_fallback"]
    assert not options["request_lock"].locked()


def test_cloud_failure_does_not_send_image_to_text_local_model():
    calls = []

    async def local(system, prompt):
        calls.append((system, prompt))
        return "should not be used"

    async def fail_cloud(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    options = common(local_response_async=local, ask_cloud_locked=fail_cloud)
    try:
        run(ask_ai("system", "describe", images=[b"image"], **options))
    except RuntimeError as error:
        assert "provider unavailable" in str(error)
    else:
        raise AssertionError("image failure should not use text-only local inference")
    assert calls == []
    assert not options["request_lock"].locked()


def test_local_only_mode_uses_local_model_and_never_calls_cloud():
    calls = []

    async def local(system, prompt):
        calls.append("local")
        return "offline answer"

    async def cloud(*args, **kwargs):
        calls.append("cloud")
        return "unexpected"

    options = common(
        openrouter_enabled=False,
        local_response_async=local,
        ask_cloud_locked=cloud,
    )
    assert run(ask_ai("system", "hello", **options)) == "offline answer"
    assert calls == ["local"]


def test_background_work_never_runs_local_model_in_local_only_mode():
    calls = []

    async def local(system, prompt):
        calls.append("local")
        return "unexpected"

    options = common(openrouter_enabled=False, local_response_async=local)
    try:
        run(ask_ai("system", "memory", background=True, **options))
    except Deferred:
        pass
    else:
        raise AssertionError("background work should be deferred")
    assert calls == []



def test_quota_error_does_not_count_as_provider_failure_or_stick_probe():
    class QuotaLimit(RuntimeError):
        pass

    async def quota_exhausted(*args, **kwargs):
        raise QuotaLimit("daily quota exhausted")

    from provider_resilience import ProviderCircuitBreaker
    now = [0.0]
    breaker = ProviderCircuitBreaker(failure_threshold=1, cooldown_seconds=1, clock=lambda: now[0])
    breaker.record_failure()
    now[0] = 2.0  # The next request is the one permitted half-open probe.
    events = []
    options = common(
        ask_cloud_locked=quota_exhausted,
        diagnostic=lambda name, **kwargs: events.append(name),
    )
    options["provider_breaker"] = breaker
    options["quota_error_types"] = (QuotaLimit,)
    assert run(ask_ai("system", "hello", **options)) == "local answer"
    assert breaker.failure_count == 1
    assert events == ["local_model_fallback"]
    # A quota response must release the probe so the provider can be retried later.
    assert breaker.allow_request() is True
    breaker.abandon_probe()

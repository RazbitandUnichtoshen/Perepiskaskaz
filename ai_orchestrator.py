"""AI request arbitration shared by cloud and local inference."""
import asyncio
import time
from provider_resilience import ProviderCircuitBreaker

# Process-local state: restarting the runtime is a recovery boundary.
_DEFAULT_PROVIDER_BREAKER = ProviderCircuitBreaker()

async def ask_ai(system, prompt, *, temperature=0.7, images=None, background=False,
                 openrouter_enabled=True, diagnostic, request_lock, local_response_async,
                 ask_cloud_locked, quota_is_blocked, daily_quota_notice_sent,
                 background_deferred_error, provider_breaker=None, quota_error_types=()):
    """Prioritize user replies, defer background work, and use local text fallback."""
    breaker = provider_breaker or _DEFAULT_PROVIDER_BREAKER
    if not openrouter_enabled:
        diagnostic("openrouter_disabled", stage="local_only")
        if background:
            raise background_deferred_error("Фоновый ИИ-анализ отключён в режиме локального тестирования")
        if images:
            raise RuntimeError("В режиме без OpenRouter локальная Qwen3 не умеет анализировать изображения.")
        local_answer = await local_response_async(system, prompt)
        if local_answer:
            diagnostic("local_model_direct", reason="openrouter_disabled")
            return local_answer
        diagnostic("local_only_unavailable")
        raise RuntimeError("OpenRouter отключён, а локальная Qwen3 недоступна. Проверь загрузку модели и перезапусти Сказа.")

    if not quota_is_blocked():
        daily_quota_notice_sent.clear()
    if background and request_lock.locked():
        diagnostic("openrouter_background_deferred", stage="busy_queue")
        raise background_deferred_error("Фоновый анализ отложен: сейчас Сказ отвечает собеседнику")

    if not breaker.allow_request():
        state = breaker.snapshot()
        diagnostic("openrouter_circuit_open", stage="provider_cooldown",
                   cooldown_remaining_seconds=state["cooldown_remaining_seconds"],
                   failure_count=state["failures"])
        if background:
            raise background_deferred_error("Фоновая задача отложена: облачный провайдер временно недоступен")
        if not images:
            local_answer = await local_response_async(system, prompt)
            if local_answer:
                diagnostic("local_model_fallback", reason="provider_circuit_open")
                return local_answer
        raise RuntimeError("Облачный провайдер временно приостановлен после повторных ошибок; попробуй позже.")

    wait_started = time.monotonic()
    try:
        await asyncio.wait_for(request_lock.acquire(), timeout=13)
    except asyncio.TimeoutError as error:
        breaker.abandon_probe()
        diagnostic("openrouter_queue_timeout", elapsed_ms=int((time.monotonic() - wait_started) * 1000), stage="user_queue")
        if not background and not images:
            local_answer = await local_response_async(system, prompt)
            if local_answer:
                diagnostic("local_model_fallback", reason="openrouter_queue_timeout")
                return local_answer
        raise RuntimeError("Очередь связи с ИИ занята. Попробуй ещё раз через несколько секунд.") from error
    except BaseException:
        breaker.abandon_probe()
        raise

    try:
        try:
            answer = await ask_cloud_locked(system, prompt, temperature, images, deadline_seconds=10 if background else 32)
            breaker.record_success()
            return answer
        except Exception as error:
            if isinstance(error, quota_error_types):
                # Quota/deferred work is not provider health; release a half-open probe.
                breaker.abandon_probe()
            else:
                breaker.record_failure()
                diagnostic("openrouter_circuit_failure", stage="provider_failure", failure_count=breaker.failure_count)
            if not background and not images:
                local_answer = await local_response_async(system, prompt)
                if local_answer:
                    diagnostic("local_model_fallback", reason=type(error).__name__)
                    return local_answer
            raise
        except BaseException:
            breaker.abandon_probe()
            raise
    finally:
        request_lock.release()

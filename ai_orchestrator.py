"""AI request arbitration shared by cloud and local inference.

The Telegram adapter injects its lock, provider call, local runtime, quota gate,
and exception type. This keeps queue policy testable without importing bot.py.
"""
import asyncio
import time


async def ask_ai(
    system,
    prompt,
    *,
    temperature=0.7,
    images=None,
    background=False,
    openrouter_enabled=True,
    diagnostic,
    request_lock,
    local_response_async,
    ask_cloud_locked,
    quota_is_blocked,
    daily_quota_notice_sent,
    background_deferred_error,
):
    """Prioritize user replies, defer background work, and use local text fallback."""
    if not openrouter_enabled:
        diagnostic("openrouter_disabled", stage="local_only")
        if background:
            raise background_deferred_error(
                "Фоновый ИИ-анализ отключён в режиме локального тестирования"
            )
        if images:
            raise RuntimeError(
                "В режиме без OpenRouter локальная Qwen3 не умеет анализировать изображения."
            )
        local_answer = await local_response_async(system, prompt)
        if local_answer:
            diagnostic("local_model_direct", reason="openrouter_disabled")
            return local_answer
        diagnostic("local_only_unavailable")
        raise RuntimeError(
            "OpenRouter отключён, а локальная Qwen3 недоступна. "
            "Проверь загрузку модели и перезапусти Сказа."
        )

    if not quota_is_blocked():
        daily_quota_notice_sent.clear()

    if background and request_lock.locked():
        diagnostic("openrouter_background_deferred", stage="busy_queue")
        raise background_deferred_error(
            "Фоновый анализ отложен: сейчас Сказ отвечает собеседнику"
        )

    wait_started = time.monotonic()
    try:
        await asyncio.wait_for(request_lock.acquire(), timeout=13)
    except asyncio.TimeoutError as error:
        diagnostic(
            "openrouter_queue_timeout",
            elapsed_ms=int((time.monotonic() - wait_started) * 1000),
            stage="user_queue",
        )
        if not background and not images:
            local_answer = await local_response_async(system, prompt)
            if local_answer:
                diagnostic("local_model_fallback", reason="openrouter_queue_timeout")
                return local_answer
        raise RuntimeError(
            "Очередь связи с ИИ занята. Попробуй ещё раз через несколько секунд."
        ) from error

    try:
        try:
            return await ask_cloud_locked(
                system,
                prompt,
                temperature,
                images,
                deadline_seconds=10 if background else 32,
            )
        except Exception as error:
            if not background and not images:
                local_answer = await local_response_async(system, prompt)
                if local_answer:
                    diagnostic(
                        "local_model_fallback",
                        reason=type(error).__name__,
                    )
                    return local_answer
            raise
    finally:
        request_lock.release()

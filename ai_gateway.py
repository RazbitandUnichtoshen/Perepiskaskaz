"""OpenRouter HTTP transport; provider policy is isolated from Telegram handlers."""
import asyncio
import json
import random
import time

import aiohttp


async def ask_openrouter_locked(
    system,
    prompt,
    temperature=0.7,
    images=None,
    deadline_seconds=32,
    *,
    api_key,
    model,
    fallback_models,
    free_model_quota,
    diagnostic,
    logger,
    runtime_status,
    is_free_model,
    is_daily_free_limit,
    build_content,
    has_unexpected_script,
    safe_provider_code,
    daily_quota_error=RuntimeError,
    http_client=aiohttp,
):
    """Call OpenRouter with account-wide quota detection and bounded retries.

    All application-specific state and side effects are injected by the caller.
    This module owns only request construction, provider failover and HTTP policy.
    """
    if not api_key:
        diagnostic("openrouter_missing_key", stage="configuration")
        raise RuntimeError("Не задан OPENROUTER_API_KEY")

    models = []
    for candidate in [model, *fallback_models]:
        if candidate and candidate not in models:
            models.append(candidate)
    if not models:
        raise RuntimeError("Не настроена ни одна модель OpenRouter")

    payload = {
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": build_content(prompt, images)},
        ],
        "temperature": temperature,
        "max_tokens": 900,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://openrouter.ai/",
        "X-Title": "Slomaniy Skaz Chronicle",
    }
    timeout = http_client.ClientTimeout(total=18, connect=8, sock_read=12)
    retry_delays = (1, 3)
    failures = []
    started = time.monotonic()
    deadline = started + deadline_seconds
    authentication_failed = False

    async with http_client.ClientSession(timeout=timeout) as session:
        for candidate_model in models:
            if is_free_model(candidate_model) and free_model_quota.is_blocked():
                diagnostic(
                    "openrouter_free_model_skipped",
                    model=candidate_model,
                    quota_reset_at=free_model_quota.reset_at_iso(),
                    stage="daily_quota",
                )
                continue

            payload["model"] = candidate_model
            model_done = False
            for attempt in range(len(retry_delays) + 1):
                remaining = deadline - time.monotonic()
                if remaining <= 1:
                    failures.append(f"общий лимит ожидания {deadline_seconds} секунд исчерпан")
                    model_done = True
                    break

                request_timeout = http_client.ClientTimeout(
                    total=min(18, remaining),
                    connect=min(8, remaining),
                    sock_read=min(14, remaining),
                )
                try:
                    async with session.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        json=payload,
                        headers=headers,
                        timeout=request_timeout,
                    ) as response:
                        raw = await response.text()
                        try:
                            data = json.loads(raw) if raw else {}
                        except ValueError:
                            data = {}

                        if response.status == 429 and is_daily_free_limit(data):
                            reset_at = free_model_quota.block_until_reset()
                            error = data.get("error", {}) if isinstance(data, dict) else {}
                            message = error.get("message", "") if isinstance(error, dict) else ""
                            code = error.get("code", "") if isinstance(error, dict) else ""
                            diagnostic(
                                "openrouter_free_daily_limit",
                                model=candidate_model,
                                http_status=429,
                                provider_code=code,
                                provider_message=message,
                                quota_reset_at=reset_at.isoformat(),
                                stage="account_quota",
                            )
                            logger.warning(
                                "OpenRouter account free-model daily quota exhausted; pausing free routes until %s",
                                reset_at.isoformat(),
                            )
                            failures.append("дневной лимит бесплатных моделей исчерпан")
                            model_done = True
                            break

                        if response.status == 429 or response.status >= 500:
                            retry_after = response.headers.get("Retry-After")
                            if attempt < len(retry_delays):
                                try:
                                    delay = min(20, max(1, float(retry_after))) if retry_after else retry_delays[attempt]
                                except (TypeError, ValueError):
                                    delay = retry_delays[attempt]
                                delay = min(delay, max(0.5, deadline - time.monotonic() - 1))
                                diagnostic(
                                    "openrouter_retry",
                                    model=candidate_model,
                                    http_status=response.status,
                                    attempt=attempt + 1,
                                    retry_after=delay,
                                )
                                logger.warning(
                                    "OpenRouter temporary HTTP %s for %s; retrying",
                                    response.status,
                                    candidate_model,
                                )
                                await asyncio.sleep(delay + random.uniform(0, 0.25))
                                continue

                        if response.status >= 400:
                            error = data.get("error", {}) if isinstance(data, dict) else {}
                            code = error.get("code") if isinstance(error, dict) else ""
                            message = error.get("message") if isinstance(error, dict) else ""
                            diagnostic(
                                "openrouter_http_error",
                                model=candidate_model,
                                http_status=response.status,
                                provider_code=code,
                                provider_message=message,
                                attempt=attempt + 1,
                            )
                            failures.append(
                                f"{candidate_model}: HTTP {response.status}"
                                + (f" ({safe_provider_code(code)})" if code else "")
                            )
                            logger.warning(
                                "OpenRouter rejected model %s with HTTP %s",
                                candidate_model,
                                response.status,
                            )
                            if response.status in (401, 403):
                                authentication_failed = True
                                model_done = True
                                break
                            model_done = True
                            break

                        try:
                            answer = data["choices"][0]["message"]["content"]
                        except (KeyError, IndexError, TypeError):
                            diagnostic(
                                "openrouter_invalid_response",
                                model=candidate_model,
                                http_status=response.status,
                                attempt=attempt + 1,
                            )
                            failures.append(f"{candidate_model}: unexpected response")
                            model_done = True
                            break

                        if not isinstance(answer, str) or not answer.strip():
                            diagnostic(
                                "openrouter_empty_response",
                                model=candidate_model,
                                http_status=response.status,
                                attempt=attempt + 1,
                            )
                            failures.append(f"{candidate_model}: empty response")
                            if attempt == 0 and time.monotonic() < deadline - 2:
                                logger.warning(
                                    "OpenRouter returned HTTP 200 without text for %s; one retry",
                                    candidate_model,
                                )
                                await asyncio.sleep(0.8)
                                continue
                            model_done = True
                            break

                        if has_unexpected_script(answer):
                            diagnostic(
                                "openrouter_output_rejected",
                                model=candidate_model,
                                reason="unexpected_script",
                                response_chars=len(answer),
                            )
                            failures.append(f"{candidate_model}: unexpected output script")
                            model_done = True
                            break

                        elapsed = int((time.monotonic() - started) * 1000)
                        diagnostic(
                            "openrouter_success",
                            model=candidate_model,
                            elapsed_ms=elapsed,
                            fallback_count=models.index(candidate_model),
                        )
                        logger.info("AI response generated by %s in %sms", candidate_model, elapsed)
                        runtime_status("Сказ подключён к Telegram. Связь с ИИ работает.")
                        return answer.strip()

                except (aiohttp.ClientError, asyncio.TimeoutError) as error:
                    diagnostic(
                        "openrouter_network_error",
                        model=candidate_model,
                        attempt=attempt + 1,
                        exception_type=type(error).__name__,
                    )
                    if attempt >= len(retry_delays):
                        failures.append(f"{candidate_model}: {type(error).__name__}")
                        model_done = True
                        break
                    delay = min(retry_delays[attempt], max(0.5, deadline - time.monotonic() - 1))
                    logger.warning(
                        "OpenRouter network/timeout error for %s; retrying",
                        candidate_model,
                    )
                    await asyncio.sleep(delay + random.uniform(0, 0.25))

            if model_done:
                if authentication_failed:
                    break
                continue

    elapsed = int((time.monotonic() - started) * 1000)
    diagnostic("openrouter_all_models_failed", elapsed_ms=elapsed, fallback_count=len(models))
    if free_model_quota.is_blocked() and not any(not is_free_model(item) for item in models):
        reset_at = free_model_quota.reset_at_iso()
        raise daily_quota_error(
            "Дневной лимит бесплатных моделей OpenRouter исчерпан; обновление ожидается " + str(reset_at)
        )
    raise RuntimeError(
        f"Не удалось получить ответ от OpenRouter за {deadline_seconds} секунд: " + "; ".join(failures)
    )

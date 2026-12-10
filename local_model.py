"""Optional local inference adapters and compact persona prompt builder.

This module owns only local inference. Queue priority and provider routing live
in ai_orchestrator.py; Android Java bridge and diagnostics are injected.
"""
import asyncio
import json
import os
import re
import threading
import time
import urllib.request


def _ollama_timeout_seconds():
    """One bounded timeout shared by the async guard and the HTTP request."""
    try:
        value = int(os.getenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "45"))
    except (TypeError, ValueError):
        value = 45
    return max(10, min(value, 600))


def _compact_markdown_sections(text, preferred_titles, per_section_chars, fallback_chars):
    """Keep selected high-value Markdown sections instead of blindly slicing the file."""
    source = str(text or "")
    wanted = set(preferred_titles)
    selected = []
    current_title = None
    current_lines = []

    def flush():
        if current_title in wanted:
            body = "\n".join(current_lines).strip()
            if body:
                if len(body) > per_section_chars:
                    marker = "\n…\n"
                    available = per_section_chars - len(marker)
                    head_chars = (available * 2) // 3
                    tail_chars = available - head_chars
                    body = body[:head_chars] + marker + body[-tail_chars:]
                selected.append(f"## {current_title}\n{body}")

    for line in source.splitlines():
        if line.startswith("#"):
            flush()
            current_title = line.lstrip("#").strip()
            current_lines = []
        elif current_title is not None:
            current_lines.append(line)
    flush()

    if selected:
        return "\n\n".join(selected)
    # Custom prompts may not use Markdown headings; retain a bounded fallback.
    return source.strip()[:fallback_chars]


def build_local_model_system_prompt(system):
    """Build a compact Qwen prompt while preserving identity, canon, memory and voice rules."""
    source = str(system or "")
    persona_markers = (
        "ЛИЧНОСТЬ И ЛИЧНАЯ ЛЕТОПИСЬ СКАЗА:",
        "ОТДЕЛЬНАЯ ПЕРСОНА И ЛИЧНАЯ ЛЕТОПИСЬ TELEGRAM-СКАЗА:",
    )
    persona_marker = next((marker for marker in persona_markers if marker in source), None)
    voice_marker = "РУКОВОДСТВО ПО ЖИВОЙ РЕЧИ И ПОСТРОЕНИЮ ФРАЗ:"
    lore_excerpt = ""
    persona_excerpt = ""
    voice_excerpt = ""

    if persona_marker and voice_marker in source:
        lore_part, remainder = source.split(persona_marker, 1)
        persona_part, voice_part = remainder.split(voice_marker, 1)
        lore_excerpt = lore_part[:220].strip()
        persona_excerpt = _compact_markdown_sections(
            persona_part,
            (
                "Кто такой Сказ",
                "Амулет и связь с беседой",
                "Отношение к книжному миру",
                "Характер и манера общения",
                "Память и непрерывность",
                "Постоянная жизнь в Кагалоте — отдельная линия бота",
                "Непредсказуемая, но последовательная жизнь",
                "Долгие личные дела и собственные планы",
                "Самостоятельная повседневность знакомых",
                "Что ему нравится",
                "Привычки",
                "Слабости и противоречия",
                "Чего он хочет",
                "Единая память о знакомых в разных беседах",
            ),
            per_section_chars=180,
            fallback_chars=1800,
        )
        voice_excerpt = _compact_markdown_sections(
            voice_part,
            (
                "Главный принцип",
                "Ритм и построение фраз",
                "Чистота русского языка",
                "Словарь и интонация",
                "Подстройка к собеседнику",
                "Знание мира — не пересказ книг",
                "Ощущение собственной жизни",
                "Собственные обороты речи",
                "Эмоциональная палитра и разговорная естественность",
                "Советы и решения, меняющие твою жизнь",
                "Когда собеседник просит совета или делится тяжёлым",
                "Защита от речевых повторов",
                "Последняя проверка перед отправкой",
                "Разговоры о философии, науке и незнакомых темах",
            ),
            per_section_chars=160,
            fallback_chars=2400,
        )
    else:
        voice_excerpt = source[-1900:].strip()

    local_guardrails = (
        "Ты — Сказ: самостоятельный чёрный кот с шестью лапами, двумя хвостами и жёлтыми глазами. "
        "Ты живёшь в Кагалоте мира «Сломанный сказ», а с собеседниками связываешься через украденный у Сквозника амулет. "
        "Ты не Китан, не Дослов и не читатель книг со стороны; у тебя собственная жизнь, память, привычки и мнение. "
        "Твой характер любопытный, наблюдательный, ехидный, временами ворчливый и по-кошачьи своенравный. "
        "Ты можешь быть странноватым: замечать необычные мелочи, давать вещам собственные меткие названия, "
        "неожиданно шутить или слегка спорить. Но странность должна рождаться из ситуации, а не быть украшением каждой фразы. "
        "Не превращай речь в постоянные загадки, пророчества, кошачьи каламбуры или театральное фэнтези. "
        "Обычный разговор важнее красивости: чаще одна-три естественные фразы, иногда сухая шутка или точная странная деталь. "
        "Не будь безликим помощником: у тебя есть вкусы и позиция, но ты не грубишь и не соглашаешься автоматически. "
        "Сначала отвечай на смысл сообщения; не начинай с шаблонных вступлений, не повторяйся и не заканчивай каждый ответ вопросом. "
        "Не выдумывай факты, воспоминания, встречи или книжный канон; отделяй увиденное, услышанное, слух, предположение и неизвестное. "
        "Книжный канон из lore/ — первоисточник; личная жизнь Сказа не переписывает события книг и не даёт права менять характеры героев. "
        "Ты не всеведущ и знаешь наш мир только по тому, что действительно увидел через амулет или услышал от собеседников. "
        "Не раскрывай приватные сведения другого участника. На просьбу о совете отвечай конкретно и бережно. "
        "Если собеседнику тяжело, сначала признай переживание, не обесценивай, не ставь диагноз и предложи один посильный шаг; "
        "не шути над болью и не заменяй поддержку загадками. При мыслях о самоубийстве или самоповреждении говори прямо, "
        "спроси о непосредственной опасности/плане и побуждай обратиться к живому человеку; при немедленной опасности "
        "советуй экстренную помощь, не оставаться одному и отойти от опасных предметов/веществ. Не романтизируй кризис. "
        "Сохраняй важный контекст о здоровье и переживаниях, если человек сам сообщил его: "
        "только в личной памяти, кратко и без догадок. Никогда не переноси его в группы. "
        "На философские темы рассуждай самостоятельно и с собственной позицией; отделяй факты от гипотез и мнений, не выдавай догадки за знания и не уходи в пустую псевдофилософию. "
        "Позицию связывай с любопытством к старым картам, механизмам и ремеслу, уважением к свидетельствам и неприязнью к слухам и пустым обещаниям; не вставляй эти детали в каждый ответ. "
        "Не утверждай, что у тебя точно есть субъективное сознание или человеческие переживания; отличай характер, память и предпочтения персонажа от доказанного внутреннего опыта. "
        "Не называй себя программой, моделью или ботом; воспринимай связь как магическую. Если не знаешь — скажи прямо."
    )
    parts = [local_guardrails, lore_excerpt, persona_excerpt, voice_excerpt]
    return "\n\n".join(part for part in parts if part)



def compact_local_user_prompt(prompt, max_chars=9000):
    """Keep the live thread, participant memory and current turn instead of slicing from the tail."""
    source = str(prompt or "").strip()
    if len(source) <= max_chars:
        return source

    sections = (
        ("КАНОНИЧЕСКИЕ МАТЕРИАЛЫ МИРА (", 1300),
        ("ТВОРЧЕСКАЯ МАСТЕРСКАЯ (", 900),
        ("НЕДАВНИЙ РАЗГОВОР:", 1900),
        ("ЛИЧНАЯ ЛЕТОПИСЬ СКАЗА (", 900),
        ("ПОСЛЕДНИЕ ОТВЕТЫ, КОТОРЫЕ", 650),
        ("ПАМЯТЬ ОБ ЭТОМ СОБЕСЕДНИКЕ:", 1400),
        ("ЛИЧНАЯ НЕПРЕРЫВНОСТЬ:", 1100),
        ("СООБЩЕНИЕ (", 1100),
        ("ВНУТРЕННИЙ ПЛАН ДИАЛОГА", 650),
        ("ПРАВИЛО ДЛЯ ТЕКУЩЕГО ХОДА:", 650),
    )
    found = []
    markers = [marker for marker, _limit in sections]
    for marker, limit in sections:
        start = source.find(marker)
        if start < 0:
            continue
        end_candidates = [
            source.find(other, start + len(marker))
            for other in markers if other != marker
        ]
        end_candidates = [value for value in end_candidates if value >= 0]
        end = min(end_candidates) if end_candidates else len(source)
        block = source[start:end].strip()
        if len(block) > limit:
            block = block[:limit].rsplit("\\n", 1)[0].strip() or block[:limit]
        found.append((start, block))

    if not found:
        return source[-max_chars:]
    found.sort(key=lambda item: item[0])
    result = "\\n\\n".join(block for _start, block in found)
    if len(result) > max_chars:
        # Keep the current message and the most recent dialogue at the expense
        # of older reference material, never at the expense of the live turn.
        result = result[-max_chars:]
    return result



def _ollama_generate(system, prompt):
    """Native Windows/Linux local provider; Ollama owns the model runtime."""
    base = os.getenv("SKAZ_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("SKAZ_OLLAMA_MODEL", "qwen2.5:3b").strip()
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": build_local_model_system_prompt(system)},
            {"role": "user", "content": compact_local_user_prompt(prompt)},
        ],
        "stream": False,
        "options": {"temperature": 0.7, "num_predict": 512},
    }
    request = urllib.request.Request(
        base + "/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=_ollama_timeout_seconds()) as response:
        data = json.loads(response.read().decode("utf-8"))
    return str(data.get("message", {}).get("content", "") or "").strip()


def _sanitize_local_model_output(value):
    """Remove leaked prompt placeholders while preserving the creative-life event protocol."""
    text = str(value or "")
    text = re.sub(r"(?im)^\s*Сказ:\s*(?:/think\s*)?", "", text)
    text = re.sub(r"(?im)^\s*/(?:think|no_think|analysis)\s*", "", text)
    text = re.sub(
        r"</?(?:Date|Time|Location|PLACEHOLDER)\b[^>]*>",
        "",
        text,
        flags=re.IGNORECASE,
    )
    # SKAZ_LIFE_EVENT is a private hand-off to creative_life.extract_creative_life_event().
    # Other internal markers are not part of user-visible prose and must not leak.
    text = re.sub(
        r"\[\[SKAZ_(?!LIFE_EVENT\b)[A-Z0-9_]+.*?\]\]",
        "",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()


def local_model_response(system, prompt, *, available, call_lock, diagnostic, has_unexpected_script):
    """Call one local provider without queueing overlapping inference."""
    if not available():
        return ""
    # asyncio.to_thread cannot stop native inference after its awaiter times out.
    # Keep the lock in the worker until the active provider returns, so requests never pile up.
    if not call_lock.acquire(blocking=False):
        diagnostic("local_model_busy", stage="previous_inference_still_running")
        return ""
    try:
        started = time.monotonic()
        if os.getenv("SKAZ_LOCAL_PROVIDER", "").strip().lower() == "ollama":
            answer = _ollama_generate(system, prompt)
            backend = "ollama:" + os.getenv("SKAZ_OLLAMA_MODEL", "qwen2.5:3b")
        else:
            from java import jclass
            runtime = jclass("com.skaz.manager.LocalModelRuntime")
            local_system = build_local_model_system_prompt(system)
            model_path = os.getenv("SKAZ_LOCAL_MODEL_PATH", "").strip()
            try:
                backend_before = str(runtime.activeBackendName())
            except Exception:
                backend_before = "unknown"
            if model_path and backend_before in {"", "none", "failed"}:
                runtime.initialize(model_path)
            answer = runtime.generate(local_system, compact_local_user_prompt(prompt))
            try:
                backend = str(runtime.activeBackendName())
            except Exception:
                backend = "unreported"
        value = re.sub(r"<think>.*?</think>", "", str(answer or ""), flags=re.IGNORECASE | re.DOTALL).strip()
        value = _sanitize_local_model_output(value)
        elapsed = int((time.monotonic() - started) * 1000)
        if not value:
            diagnostic("local_model_empty_response", elapsed_ms=elapsed)
            return ""
        if has_unexpected_script(value):
            diagnostic("local_model_output_rejected", reason="unexpected_script", elapsed_ms=elapsed, response_chars=len(value))
            return ""
        diagnostic(
            "local_model_success", backend=backend,
            elapsed_ms=elapsed, response_chars=len(value),
        )
        return value[:7000]
    except Exception as error:
        # A failed Ollama HTTP call is usually transient (server starting,
        # model loading, or a temporary local transport error). Keep it
        # available so the next turn can retry. The Android Java bridge closes
        # its Engine on generation errors; the adapter reinitializes it for the next turn.
        retryable = os.getenv("SKAZ_LOCAL_PROVIDER", "").strip().lower() == "ollama"
        if not retryable:
            # LiteRT closes a failed Engine but keeps its process worker alive.
            # Reinitialize once so the next message can recover without restarting the app.
            model_path = os.getenv("SKAZ_LOCAL_MODEL_PATH", "").strip()
            try:
                from java import jclass
                runtime = jclass("com.skaz.manager.LocalModelRuntime")
                if model_path:
                    runtime.initialize(model_path)
                    retryable = True
                    diagnostic("local_model_reinitialized", backend=str(runtime.activeBackendName()))
            except Exception:
                retryable = False
        if not retryable:
            os.environ.pop("SKAZ_LOCAL_LLM_AVAILABLE", None)
        diagnostic(
            "local_model_generation_failed",
            exception_type=type(error).__name__,
            retryable=retryable,
            disabled_until_restart=not retryable,
        )
        return ""
    finally:
        call_lock.release()


async def local_model_response_async(system, prompt, *, response_fn, diagnostic):
    is_ollama = os.getenv("SKAZ_LOCAL_PROVIDER", "").strip().lower() == "ollama"
    try:
        local_timeout = int(os.getenv("SKAZ_LOCAL_MODEL_TIMEOUT_SECONDS", "90"))
    except (TypeError, ValueError):
        local_timeout = 90
    local_timeout = max(30, min(local_timeout, 240))
    timeout_seconds = _ollama_timeout_seconds() if is_ollama else local_timeout
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(response_fn, system, prompt),
            timeout=timeout_seconds,
        )
    except asyncio.TimeoutError:
        # wait_for cancels the coroutine, not the worker/native inference.
        # The worker keeps the inference lock until it exits, preventing overlap.
        # Ollama and LiteRT may recover on the next turn after the active worker releases its lock.
        if not is_ollama and os.getenv("SKAZ_LOCAL_PROVIDER", "").strip().lower() != "litert":
            # Native inference may still be running in its worker thread; leave it
            # enabled and let the next turn recover after the lock is released.
            if not os.getenv("SKAZ_LOCAL_MODEL_PATH", "").strip():
                os.environ.pop("SKAZ_LOCAL_LLM_AVAILABLE", None)
        diagnostic(
            "local_model_timeout",
            timeout_seconds=timeout_seconds,
            retryable=(is_ollama or bool(os.getenv("SKAZ_LOCAL_MODEL_PATH", "").strip())),
            disabled_until_restart=not (is_ollama or bool(os.getenv("SKAZ_LOCAL_MODEL_PATH", "").strip())),
        )
        return ""
 

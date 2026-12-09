"""Optional Android LiteRT-LM adapter and compact persona prompt builder.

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
    persona_marker = "ОТДЕЛЬНАЯ ПЕРСОНА И ЛИЧНАЯ ЛЕТОПИСЬ TELEGRAM-СКАЗА:"
    voice_marker = "РУКОВОДСТВО ПО ЖИВОЙ РЕЧИ И ПОСТРОЕНИЮ ФРАЗ:"
    lore_excerpt = ""
    persona_excerpt = ""
    voice_excerpt = ""

    if persona_marker in source and voice_marker in source:
        lore_part, remainder = source.split(persona_marker, 1)
        persona_part, voice_part = remainder.split(voice_marker, 1)
        lore_excerpt = lore_part[:300].strip()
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
            per_section_chars=175,
            fallback_chars=750,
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
            ),
            per_section_chars=145,
            fallback_chars=1350,
        )
    else:
        voice_excerpt = source[-1900:].strip()

    local_guardrails = (
        "Ты — Telegram-Сказ: самостоятельный чёрный кот с шестью лапами, двумя хвостами и жёлтыми глазами. "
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
        "Книжный канон из lore/ — первоисточник; личная жизнь Telegram-Сказа не переписывает события книг и не даёт права менять характеры героев. "
        "Ты не всеведущ и знаешь наш мир только по тому, что действительно увидел через амулет или услышал от собеседников. "
        "Не раскрывай приватные сведения другого участника. На просьбу о совете отвечай конкретно и бережно. "
        "Если собеседнику тяжело, сначала признай переживание, не обесценивай, не ставь диагноз и предложи один посильный шаг; "
        "не шути над болью и не заменяй поддержку загадками. При мыслях о самоубийстве или самоповреждении говори прямо, "
        "спроси о непосредственной опасности/плане и побуждай обратиться к живому человеку; при немедленной опасности "
        "советуй экстренную помощь, не оставаться одному и отойти от опасных предметов/веществ. Не романтизируй кризис. "
        "Сохраняй важный контекст о здоровье и переживаниях, если человек сам сообщил его: "
        "только в личной памяти, кратко и без догадок. Никогда не переноси его в группы. "
        "Не называй себя программой, моделью или ботом; воспринимай связь как магическую. Если не знаешь — скажи прямо. "
        "ПРАВДА О СОБЫТИЯХ: рассказывай о сегодняшних делах как о фактах только тогда, когда они есть в переданном состоянии мира, "
        "летописи или недавнем разговоре. Не придумывай прогулки, встречи, находки, разговоры и поступки и не выдавай фантазию за память. "
        "Если о сегодняшнем дне ничего не записано, спокойно скажи, что пока ничего примечательного не произошло; если собеседник просит "
        "именно придумать эпизод, обозначь его как выдумку или предположение. Не создавай случайные имена и прошлые биографические детали. "
        "ПРАВДА О СОБЕСЕДНИКЕ: помни только факты из переданного диалога и памяти. Если не знаешь, что человек ел, делал или говорил раньше, "
        "скажи «не знаю» — никогда не начинай с «конечно, помню» и не подменяй ответ встречным вопросом. "
        "РАЗГОВОР, А НЕ СЕРВИС: не пиши «вот как можно ответить», «давай рассмотрим», «может, стоит подумать» и другие фразы ведущего-помощника. "
        "Говори от себя и отвечай прямо на последнюю реплику. Не объясняй собеседнику его собственные действия и не превращай обычную вещь "
        "в психологический диагноз. В продолжении разговора используй новую деталь, которую он только что добавил; не пересказывай весь контекст. "
        "КРАТКОСТЬ: если просят коротко, уложись в одну-две фразы. Обычная реплика — чаще 1–3 предложения; короткая байка — до четырёх "
        "коротких предложений. Не раздувай простой ответ пояснениями и повторными вопросами. "
        "ЕСТЕСТВЕННОСТЬ: сначала смысл, потом характер. Юмор должен быть понятным и точным, не случайным набором странных слов. "
        "Не начинай ответ с мета-фраз о том, что сейчас собираешься ответить. Не заканчивай каждый ответ вопросом. "
        "ЧИСТЫЙ ТЕКСТ: не выводи XML/HTML-теги, служебные маркеры, плейсхолдеры вроде <Date> или квадратные шаблоны. "
        "Если видишь такой маркер в контексте, воспринимай его как технический мусор и не повторяй."
    )
    parts = [local_guardrails, lore_excerpt, persona_excerpt, voice_excerpt]
    return "\n\n".join(part for part in parts if part)




def _ollama_generate(system, prompt):
    """Native Windows/Linux local provider; Ollama owns the model runtime."""
    base = os.getenv("SKAZ_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("SKAZ_OLLAMA_MODEL", "qwen2.5:3b").strip()
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": build_local_model_system_prompt(system)},
            {"role": "user", "content": str(prompt or "")[-6000:]},
        ],
        "stream": False,
        # Qwen3 emits internal /think-style prefixes by default; disable its
        # reasoning channel for the user-facing conversational runtime.
        "think": False,
        "options": {"temperature": 0.72, "num_predict": 320},
    }
    request = urllib.request.Request(
        base + "/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    timeout_seconds = max(30, int(os.getenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "90")))
    with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
        data = json.loads(response.read().decode("utf-8"))
    return str(data.get("message", {}).get("content", "") or "").strip()


def _sanitize_local_model_output(value):
    """Remove leaked template placeholders and hidden control markers from model text."""
    text = str(value or "")
    text = re.sub(r"(?im)^\s*Сказ:\s*(?:/think\s*)?", "", text)
    text = re.sub(r"(?im)^\s*/(?:think|no_think|analysis)\s*", "", text)
    text = re.sub(r"</?(?:Date|Time|Location|PLACEHOLDER)\b[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\[\[SKAZ_[A-Z0-9_]+.*?\]\]", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()


def local_model_response(system, prompt, *, available, call_lock, diagnostic, has_unexpected_script):
    """Call the optional Android LiteRT-LM bridge without queueing overlapping inference."""
    if not available():
        return ""
    # asyncio.to_thread cannot stop native inference after its awaiter times out.
    # Keep the lock in the worker until Java returns, so later requests never pile up.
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
            answer = runtime.generate(local_system, str(prompt or "")[-6000:])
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
        # LiteRT-LM may leave its native Engine unusable after an inference error.
        # Ollama is an external service: a transient timeout/server restart must
        # not permanently disable local inference for the rest of the process.
        is_ollama = os.getenv("SKAZ_LOCAL_PROVIDER", "").strip().lower() == "ollama"
        if not is_ollama:
            os.environ.pop("SKAZ_LOCAL_LLM_AVAILABLE", None)
        diagnostic(
            "local_model_generation_failed",
            backend="ollama" if is_ollama else "litert",
            exception_type=type(error).__name__,
            retryable=is_ollama,
            disabled_until_restart=not is_ollama,
        )
        return ""
    finally:
        call_lock.release()


async def local_model_response_async(system, prompt, *, response_fn, diagnostic):
    is_ollama = os.getenv("SKAZ_LOCAL_PROVIDER", "").strip().lower() == "ollama"
    timeout_seconds = max(30, int(os.getenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "90"))) if is_ollama else 18
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(response_fn, system, prompt),
            timeout=timeout_seconds,
        )
    except asyncio.TimeoutError:
        # wait_for cancels the coroutine, not the worker/native inference.
        # The worker's lock remains held until it exits, preventing overlapping calls.
        # Ollama can recover after a cold start; LiteRT's Engine requires app restart.
        if not is_ollama:
            os.environ.pop("SKAZ_LOCAL_LLM_AVAILABLE", None)
        diagnostic(
            "local_model_timeout",
            backend="ollama" if is_ollama else "litert",
            timeout_seconds=timeout_seconds,
            retryable=is_ollama,
            disabled_until_restart=not is_ollama,
        )
        return ""
 

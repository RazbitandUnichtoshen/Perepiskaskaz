import sys
from pathlib import Path
import base64
import asyncio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot import build_openrouter_content


def test_openrouter_content_stays_text_only_without_images():
    assert build_openrouter_content("hello") == "hello"


def test_openrouter_content_encodes_images_as_data_urls():
    payload = build_openrouter_content("describe this", [b"fake-jpeg"])
    assert payload[0] == {"type": "text", "text": "describe this"}
    assert payload[1]["type"] == "image_url"
    assert payload[1]["image_url"]["url"] == (
        "data:image/jpeg;base64," + base64.b64encode(b"fake-jpeg").decode("ascii")
    )


def test_openrouter_content_supports_multiple_images():
    payload = build_openrouter_content("compare", [b"one", b"two"])
    assert len(payload) == 3
    assert payload[1]["image_url"]["url"].endswith(base64.b64encode(b"one").decode("ascii"))
    assert payload[2]["image_url"]["url"].endswith(base64.b64encode(b"two").decode("ascii"))



def test_ordinary_fallback_without_ai_is_conversational():
    import bot
    answer = bot.ordinary_fallback(-100, "Сказ, привет")
    assert answer
    assert any(word in answer.lower() for word in ("привет", "здравств", "рад"))
    assert "живые голоса" not in answer.lower()


def test_ordinary_fallback_explains_distinct_identity():
    import bot
    answer = bot.ordinary_fallback(-100, "Сказ, кто ты?")
    assert "сказ" in answer.lower()
    assert "кагалоте" in answer.lower() or "кот" in answer.lower()


def test_ordinary_fallback_uses_context_for_short_followup(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    answer = bot.ordinary_fallback(
        -100, "да", context_text="Аня: Мы нашли странную дверь в подвале"
    )
    assert "двер" in answer.lower() or "продолжай" in answer.lower() or "слушаю" in answer.lower()


def test_short_agreement_without_skaz_reply_keeps_the_previous_user_topic(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    answer = bot.ordinary_fallback(
        -100, "да", context_text="Аня: Мы нашли странную дверь в подвале"
    )
    assert "двер" in answer.casefold()
    assert "слушаю" in answer.casefold() or "нить держу" in answer.casefold()


def test_ordinary_fallback_does_not_return_current_message_as_archive_hit(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: True)
    monkeypatch.setattr(bot, "search_messages", lambda chat_id, query, limit: [
        {"telegram_message_id": 77, "display_name": "Путник", "created_at": "сейчас",
         "message": "Где находится дверь"}
    ])
    answer = bot.ordinary_fallback(-100, "где находится дверь", seed=77)
    assert "Погоди" not in answer
    assert any(word in answer.lower() for word in ("не хочу отвечать", "не уверен", "подробност"))
    assert "могу попробовать разобраться" not in answer.lower()




def test_ordinary_fallback_can_search_saved_text(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: True)
    monkeypatch.setattr(bot, "search_messages", lambda chat_id, query, limit: [
        {"display_name": "Путник", "created_at": "вчера", "message": "Нашли старую запись"}
    ])
    answer = bot.ordinary_fallback(-100, "@chronicle где артефакт")
    assert "старую запись" in answer
    assert "Нашли старую запись" in answer


def test_ordinary_fallback_is_honest_about_images():
    import bot
    answer = bot.ordinary_fallback(-100, "[photo]", has_image=True)
    assert any(word in answer.lower() for word in ("не могу", "не стану делать вид"))
    assert any(word in answer.lower() for word in ("рассмотреть", "разглядел"))



def test_memory_merge_preserves_old_facts_and_combines_evidence():
    from bot import merge_group_memory
    previous = {
        "events": [{"text": "Открыли старую таверну", "participants": ["Аня"],
                    "status": "confirmed", "evidence_ids": ["10"]}]
    }
    incoming = {
        "events": [{"text": "Открыли старую таверну", "participants": ["Борис"],
                    "status": "tentative", "evidence_ids": ["11"]},
                   {"text": "Нашли спрятанный ключ", "participants": ["Китан"],
                    "status": "confirmed", "evidence_ids": ["12"]}]
    }
    merged = merge_group_memory(previous, incoming)
    assert len(merged["events"]) == 2
    tavern = merged["events"][0]
    assert tavern["evidence_ids"] == ["10", "11"]
    assert tavern["participants"] == ["Аня", "Борис"]
    assert tavern["status"] == "confirmed"


def test_memory_merge_caps_oldest_items_without_erasing_recent():
    from bot import merge_group_memory
    previous = {"events": [
        {"text": f"Событие {i}", "participants": [], "status": "confirmed", "evidence_ids": []}
        for i in range(65)
    ]}
    merged = merge_group_memory(previous, {"events": []}, per_category_limit=60)
    assert len(merged["events"]) == 60
    assert merged["events"][0]["text"] == "Событие 5"
    assert merged["events"][-1]["text"] == "Событие 64"



def test_skaz_name_mention_works_without_bot_username():
    from bot import is_bot_mentioned
    assert is_bot_mentioned("Сказ, ты здесь?", None)
    assert is_bot_mentioned("эй, @SomeBot", "SomeBot")
    assert not is_bot_mentioned("просто поговорили", None)


def test_dialogue_session_default_is_three_minutes():
    import bot
    assert bot.DIALOGUE_SESSION_SECONDS >= 180



def test_fallback_answers_how_are_you_like_a_person(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    answer = bot.ordinary_fallback(-100, "Сказ, как дела?")
    assert "а ты" in answer.lower() or "у тебя" in answer.lower()
    assert "уточни одну вещь" not in answer.lower()


def test_fallback_does_not_invent_skaz_activity_without_world_state():
    import bot
    answer = bot.ordinary_fallback(-100, "Сказ, чем занимаешься?")
    assert "не могу свериться" in answer.lower()
    assert "сижу на чердаке" not in answer.lower()
    assert "перебираю находки" not in answer.lower()


def test_fallback_uses_confirmed_world_state_for_skaz_activity():
    import bot
    answer = bot.ordinary_fallback(
        -100,
        "Сказ, чем занимаешься?",
        life_state={
            "location": "в старой башне",
            "weather": "мелкий дождь",
            "adventure": "Чиню фонарь у лестницы.",
        },
    )
    assert "старой башне" in answer.lower()
    assert "чиню фонарь" in answer.lower()


def test_fallback_does_not_invent_a_quiet_day_without_world_state():
    import bot
    answer = bot.ordinary_fallback(-100, "Сказ, как дела?")
    assert "не хочу выдумывать" in answer.lower()
    assert "без больших происшествий" not in answer.lower()


def test_proactive_join_is_limited_to_group_chats(monkeypatch):
    import bot
    monkeypatch.setattr(bot.random, "random", lambda: 0.0)
    message = "Кстати, как думаете, почему в старой таверне никто не зажигает лампы?"
    assert bot.should_proactively_join("supergroup", message, 1000, None)
    assert not bot.should_proactively_join("private", message, 1000, None)


def test_proactive_join_respects_cooldown_and_short_messages(monkeypatch):
    import bot
    monkeypatch.setattr(bot.random, "random", lambda: 0.0)
    message = "Кстати, как думаете, почему в старой таверне никто не зажигает лампы?"
    assert not bot.should_proactively_join("group", message, 1000, 500)
    assert not bot.should_proactively_join("group", "Привет!", 1000, None)


def test_proactive_join_is_rare(monkeypatch):
    import bot
    message = "Кстати, как думаете, почему в старой таверне никто не зажигает лампы?"
    monkeypatch.setattr(bot.random, "random", lambda: 0.5)
    assert not bot.should_proactively_join("group", message, 1000, None)


def test_skaz_system_prompt_loads_dedicated_natural_voice_guide():
    import bot
    prompt = bot.build_skaz_system_prompt()
    assert "РУКОВОДСТВО ПО ЖИВОЙ РЕЧИ" in prompt
    assert "Чередуй короткие и средние предложения" in prompt
    assert "Не заканчивай каждый ответ вопросом" in prompt
    assert "Основной язык — естественный современный русский" in prompt
    assert "Не обращайся к собеседнику именами книжных персонажей" in prompt
    assert "Проверь согласование слов, падежи и завершённость предложений" in prompt


def test_system_prompt_encourages_original_but_clear_expressions():
    import bot
    prompt = bot.build_skaz_system_prompt().casefold()
    assert "собственные обороты речи" in prompt
    assert "смысл всё равно должен считываться" in prompt
    assert "не повторяй недавно использованные" in prompt



def test_local_model_does_not_queue_behind_an_inference_still_running(monkeypatch):
    import bot

    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    events = []
    monkeypatch.setattr(bot, "record_diagnostic", lambda name, **kwargs: events.append(name))
    assert bot._LOCAL_MODEL_CALL_LOCK.acquire(blocking=False)
    try:
        assert bot._local_model_response("system", "prompt") == ""
    finally:
        bot._LOCAL_MODEL_CALL_LOCK.release()
    assert events == ["local_model_busy"]


def test_local_model_failure_disables_unrecoverable_bridge_until_restart(monkeypatch):
    import os
    import sys
    import types
    import bot

    class BrokenRuntime:
        def generate(self, system, prompt):
            raise RuntimeError("native inference failed")

    java_module = types.ModuleType("java")
    java_module.jclass = lambda name: BrokenRuntime()
    monkeypatch.setitem(sys.modules, "java", java_module)
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    monkeypatch.setattr(bot, "record_diagnostic", lambda *args, **kwargs: None)

    assert bot._local_model_response("system", "prompt") == ""
    assert os.getenv("SKAZ_LOCAL_LLM_AVAILABLE") is None
    assert bot._LOCAL_MODEL_CALL_LOCK.acquire(blocking=False)
    bot._LOCAL_MODEL_CALL_LOCK.release()


def test_openrouter_auth_failure_skips_remaining_models(monkeypatch):
    import bot

    calls = []

    class FakeResponse:
        status = 401
        headers = {}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def text(self):
            return '{"error":{"code":401,"message":"invalid API key"}}'

    class FakeSession:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        def post(self, url, **kwargs):
            calls.append(kwargs.get("json", {}).get("model"))
            return FakeResponse()

    monkeypatch.setattr(bot.aiohttp, "ClientSession", FakeSession)
    monkeypatch.setattr(bot, "API_KEY", "test-key")
    monkeypatch.setattr(bot, "MODEL", "provider/model-a")
    monkeypatch.setattr(bot, "FALLBACK_MODELS", ["provider/model-b", "provider/model-c"])
    monkeypatch.setattr(bot, "free_model_quota", bot.FreeModelQuota())
    monkeypatch.setattr(bot, "record_diagnostic", lambda *args, **kwargs: None)

    try:
        asyncio.run(bot._ask_ai_locked("system", "prompt", deadline_seconds=3))
    except RuntimeError as error:
        assert "OpenRouter" in str(error)
    else:
        raise AssertionError("authentication failure must not return a response")

    assert calls == ["provider/model-a"]


def test_local_model_timeout_disables_provider_until_restart(monkeypatch):
    import os
    import bot

    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    events = []

    async def timeout_without_starting_worker(awaitable, timeout):
        awaitable.close()
        raise asyncio.TimeoutError()

    monkeypatch.setattr(bot.asyncio, "wait_for", timeout_without_starting_worker)
    monkeypatch.setattr(bot, "record_diagnostic", lambda name, **kwargs: events.append(name))

    assert asyncio.run(bot._local_model_response_async("system", "prompt")) == ""
    assert os.getenv("SKAZ_LOCAL_LLM_AVAILABLE") is None
    assert events == ["local_model_timeout"]


def test_ask_ai_uses_local_model_when_openrouter_key_is_missing(monkeypatch):
    import bot

    monkeypatch.setattr(bot, "API_KEY", "")
    monkeypatch.setattr(bot, "_local_model_response", lambda system, prompt: "Ответ без облачного ключа")
    assert asyncio.run(bot.ask_ai("system", "prompt")) == "Ответ без облачного ключа"


def test_background_ai_task_never_falls_back_to_local_model(monkeypatch):
    import bot

    async def fail_online(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    called = []
    monkeypatch.setattr(bot, "_ask_ai_locked", fail_online)
    monkeypatch.setattr(bot, "_local_model_response", lambda *args: called.append(args) or "unexpected")

    try:
        asyncio.run(bot.ask_ai("system", "prompt", background=True))
    except RuntimeError:
        pass
    else:
        raise AssertionError("background task should defer instead of running local inference")
    assert not called


def test_ask_ai_uses_local_model_after_provider_failure(monkeypatch):
    import bot

    async def fail_online(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(bot, "_ask_ai_locked", fail_online)
    monkeypatch.setattr(bot, "_local_model_response", lambda system, prompt: "Ответ от локальной модели")
    assert asyncio.run(bot.ask_ai("system", "prompt")) == "Ответ от локальной модели"


def test_ask_ai_does_not_send_images_to_text_local_model(monkeypatch):
    import bot

    async def fail_online(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    called = []
    monkeypatch.setattr(bot, "_ask_ai_locked", fail_online)
    monkeypatch.setattr(bot, "_local_model_response", lambda *args: called.append(args) or "unexpected")
    try:
        asyncio.run(bot.ask_ai("system", "prompt", images=[b"image"]))
    except RuntimeError:
        pass
    else:
        raise AssertionError("image request should remain on the existing image fallback")
    assert not called


def test_ask_ai_uses_local_model_when_online_queue_times_out(monkeypatch):
    import bot

    class BusyLock:
        def locked(self):
            return False

        async def acquire(self):
            raise asyncio.TimeoutError()

        def release(self):
            pass

    monkeypatch.setattr(bot, "_AI_REQUEST_LOCK", BusyLock())
    monkeypatch.setattr(bot, "_local_model_response", lambda system, prompt: "Ответ без ожидания очереди")
    assert asyncio.run(bot.ask_ai("system", "prompt")) == "Ответ без ожидания очереди"


def test_core_greetings_avoid_recent_opening_and_remain_stable():
    from core_engine import respond

    previous = "Привет. Рад, что заглянул. Как день проходит?"
    context = f"Сказ: {previous}"
    first = respond("Привет", context=context)
    second = respond("Привет", context=context)
    assert first == second
    assert first != previous


def test_core_thanks_avoid_repeating_recent_reply():
    from core_engine import respond

    previous = "Да пустяки. Рад, если пригодилось."
    answer = respond("Спасибо", context=f"Сказ: {previous}")
    assert answer != previous


def test_fallback_avoids_recent_reply_from_current_user_memory(monkeypatch):
    import bot

    calls = []
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    monkeypatch.setattr(
        bot, "get_skaz_diary",
        lambda chat_id, limit, user_id: calls.append((chat_id, limit, user_id)) or [
            {"reply": "Тут я пока не уверен. Расскажешь чуть подробнее?"}
        ],
    )
    answer = bot.ordinary_fallback(
        -100, "Почему так получилось?", seed=77, user_id=42,
    )
    assert answer != "Тут я пока не уверен. Расскажешь чуть подробнее?"
    assert calls == [(-100, 8, 42)]


def test_fallback_uses_recent_session_replies_when_no_memory_is_available(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)

    previous = "Слушаю тебя. Рассказывай дальше, не бросай историю на самом интересном месте."
    answer = bot.ordinary_fallback(
        -100, "Что думаешь?", seed=78,
        context_text=f"Сказ: {previous}",
    )
    assert answer != previous


def test_fallback_does_not_read_another_users_reply_history(monkeypatch):
    import bot

    calls = []
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    monkeypatch.setattr(bot, "get_skaz_diary", lambda *args, **kwargs: calls.append(args) or [])
    bot.ordinary_fallback(-100, "Почему так вышло?", seed=79)
    assert calls == []


def test_fallback_does_not_quote_its_own_previous_message(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    answer = bot.ordinary_fallback(
        -100, "Что происходит в городе?",
        context_text="Dementia: Чем занимаешься, Сказ?\nСказ: Сейчас я на чердаке старого дома."
    )
    assert "чердаке" not in answer.lower()
    assert "что только что сказал" not in answer.lower()
    assert "не хочу выдавать догадки за новости" in answer.lower()


def test_fallback_reacts_to_cat_instead_of_repeating_generic_question(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    answer = bot.ordinary_fallback(-100, "Да вот глажу свою кошку Заплатку")
    assert "Заплатке" in answer
    assert "к чему это привело" not in answer.lower()


def test_fallback_acknowledgement_does_not_echo_previous_bot_turn(monkeypatch):
    import bot
    monkeypatch.setattr(bot, "is_enabled", lambda chat_id: False)
    answer = bot.ordinary_fallback(
        -100, "Интересно",
        context_text="Dementia: Что происходит в городе?\nСказ: Я слушаю. Ты про чердак?"
    )
    assert "чердак" not in answer.lower()
    assert any(word in answer.lower() for word in ("я слушаю", "подумать", "задумал"))


def test_local_model_success_is_diagnosed_without_saving_response(monkeypatch):
    import sys
    import types
    import bot

    events = []
    class ReadyRuntime:
        def generate(self, system, prompt):
            return "Ответ от Qwen."
        def activeBackendName(self):
            return "GPU"

    java_module = types.ModuleType("java")
    java_module.jclass = lambda name: ReadyRuntime()
    monkeypatch.setitem(sys.modules, "java", java_module)
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    monkeypatch.setattr(bot, "record_diagnostic", lambda name, **kwargs: events.append((name, kwargs)))

    answer = bot._local_model_response("system", "prompt")

    assert answer == "Ответ от Qwen."
    assert len(events) == 1
    assert events[0][0] == "local_model_success"
    assert events[0][1]["backend"] == "GPU"
    assert events[0][1]["response_chars"] == len(answer)
    assert "response" not in events[0][1]
    assert "prompt" not in events[0][1]


def test_mixed_cjk_script_is_detected_as_corrupted_russian_output():
    from bot import has_unexpected_script

    assert has_unexpected_script("Всё так好吗?")
    assert not has_unexpected_script("Привет. Рад тебя слышать.")


def test_local_model_mixed_script_output_is_rejected_without_logging_text(monkeypatch):
    import sys
    import types
    import bot

    events = []
    class CorruptRuntime:
        def generate(self, system, prompt):
            return "Привет 好"
        def activeBackendName(self):
            return "GPU"

    java_module = types.ModuleType("java")
    java_module.jclass = lambda name: CorruptRuntime()
    monkeypatch.setitem(sys.modules, "java", java_module)
    monkeypatch.setenv("SKAZ_LOCAL_LLM_AVAILABLE", "1")
    monkeypatch.setattr(bot, "record_diagnostic", lambda name, **kwargs: events.append((name, kwargs)))

    assert bot._local_model_response("system", "prompt") == ""
    assert events[0][0] == "local_model_output_rejected"
    assert events[0][1]["reason"] == "unexpected_script"
    assert "response" not in events[0][1]



def test_local_model_system_prompt_preserves_persona_and_voice_after_long_lore():
    from bot import build_local_model_system_prompt

    system = (
        "LORE_PREFIX " * 400
        + "ОТДЕЛЬНАЯ ПЕРСОНА И ЛИЧНАЯ ЛЕТОПИСЬ TELEGRAM-СКАЗА:"
        + "PERSONA_SECTION: Сказ — отдельный персонаж, не Китан."
        + "РУКОВОДСТВО ПО ЖИВОЙ РЕЧИ И ПОСТРОЕНИЮ ФРАЗ:"
        + "VOICE_RULES: естественный русский, без повторов и шаблонных вступлений."
    )
    compact = build_local_model_system_prompt(system)

    assert "PERSONA_SECTION" in compact
    assert "VOICE_RULES" in compact
    assert "Ты не Китан" in compact
    assert len(compact) <= 4000


def test_local_model_system_prompt_supports_custom_system_text():
    from bot import build_local_model_system_prompt

    compact = build_local_model_system_prompt("CUSTOM_VOICE_RULES")

    assert "CUSTOM_VOICE_RULES" in compact
    assert "Ты — Telegram-Сказ" in compact


def test_local_model_prompt_selects_late_persona_and_voice_sections():
    from bot import build_local_model_system_prompt

    persona = (
        "# Персона Сказа\n"
        "## Кто такой Сказ\nСамостоятельный чёрный кот.\n"
        "## Неважный длинный раздел\n" + ("FILLER_PERSONA " * 300) + "\n"
        "## Единая память о знакомых в разных беседах\n"
        "Личное из ЛС не раскрывать в группе.\n"
    )
    voice = (
        "# Голос Сказа\n"
        "## Главный принцип\nРазговаривай естественно.\n"
        "## Чистота русского языка\nГовори по-русски без случайных английских слов.\n"
        "## Последняя проверка перед отправкой\n"
        "Проверь падежи, прямой ответ и повторы.\n"
        "## Неважный хвост\n"
        + ("FILLER_VOICE " * 300)
    )
    system = (
        "LORE " * 300
        + "ОТДЕЛЬНАЯ ПЕРСОНА И ЛИЧНАЯ ЛЕТОПИСЬ TELEGRAM-СКАЗА:\n"
        + persona
        + "\nРУКОВОДСТВО ПО ЖИВОЙ РЕЧИ И ПОСТРОЕНИЮ ФРАЗ:\n"
        + voice
    )

    compact = build_local_model_system_prompt(system)

    assert "Самостоятельный чёрный кот" in compact
    assert "Личное из ЛС не раскрывать в группе" in compact
    assert "Чистота русского языка" in compact
    assert "Проверь падежи, прямой ответ и повторы" in compact
    assert "FILLER_PERSONA" not in compact
    assert "FILLER_VOICE" not in compact
    assert len(compact) < 8000


def test_local_model_prompt_keeps_real_persona_and_voice_tail_sections():
    from bot import build_local_model_system_prompt, build_skaz_system_prompt

    compact = build_local_model_system_prompt(build_skaz_system_prompt())

    assert "Единая память о знакомых в разных беседах" in compact
    assert "Долгие личные дела и собственные планы" in compact
    assert "Чистота русского языка" in compact
    assert "Последняя проверка перед отправкой" in compact
    assert "Советы и решения, меняющие твою жизнь" in compact
    assert len(compact) < 8000



def test_openrouter_disabled_uses_local_model_without_calling_cloud(monkeypatch):
    import bot

    calls = []
    async def local(system, prompt):
        calls.append(("local", prompt))
        return "Ответ локальной модели"
    async def cloud(*args, **kwargs):
        calls.append(("cloud", args, kwargs))
        return "Облачный ответ"

    monkeypatch.setattr(bot, "OPENROUTER_ENABLED", False)
    monkeypatch.setattr(bot, "_local_model_response_async", local)
    monkeypatch.setattr(bot, "_ask_ai_locked", cloud)
    answer = asyncio.run(bot.ask_ai("system", "привет"))

    assert answer == "Ответ локальной модели"
    assert calls == [("local", "привет")]


def test_openrouter_disabled_does_not_fallback_to_cloud_when_local_missing(monkeypatch):
    import bot

    calls = []
    async def local(system, prompt):
        calls.append("local")
        return ""
    async def cloud(*args, **kwargs):
        calls.append("cloud")
        return "Облачный ответ"

    monkeypatch.setattr(bot, "OPENROUTER_ENABLED", False)
    monkeypatch.setattr(bot, "_local_model_response_async", local)
    monkeypatch.setattr(bot, "_ask_ai_locked", cloud)

    try:
        asyncio.run(bot.ask_ai("system", "привет"))
        assert False, "local-only mode must fail clearly when Qwen is unavailable"
    except RuntimeError as error:
        assert "OpenRouter отключён" in str(error)
    assert calls == ["local"]



def test_canon_history_recording_is_shared_by_offline_and_ai_reply_paths():
    import ast
    import inspect
    import bot

    tree = ast.parse(inspect.getsource(bot.respond))
    function = next(node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "respond")
    calls = [
        node for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "record_canon_stories_from_reply"
    ]
    assert len(calls) == 1
    call = calls[0]
    call_statements = [
        statement for statement in function.body
        if isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Call)
        and isinstance(statement.value.func, ast.Name)
        and statement.value.func.id == "record_canon_stories_from_reply"
    ]
    assert len(call_statements) == 1
    call_statement = call_statements[0]
    response_try = next(node for node in function.body if isinstance(node, ast.Try))
    assert call_statement.lineno > response_try.end_lineno
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "record_canon_stories_from_reply"
        for node in ast.walk(response_try)
    )
    delivery_calls = [
        node for node in ast.walk(response_try)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "send_reply_parts"
    ]
    assert len(delivery_calls) == 2  # normal answer and fallback answer
    assert call_statement.lineno > max(node.lineno for node in delivery_calls)


def test_book_lore_retrieval_returns_matching_source_passages(monkeypatch):
    import bot

    monkeypatch.setattr(bot, "LORE_DOCS", [
        ("books/Книга-1-Оборот.md", "# Серобор и Кагалот\n\nУтром на третий день дорога пошла в гору, и я наконец увидел то, чего ждал: тонкую, грязную нитку дыма над кромкой леса. Дым на горизонте означал Кагалот."),
        ("characters/kitan.md", "# Китан\n\nУ ворот Кагалота он назвался чужим именем, которое записал Гарт."),
        ("books/other.md", "# Другая глава\n\nВ главе говорится о дальнем море."),
    ])

    result = bot.relevant_lore("Когда Китан увидел Кагалот после Серобора?")

    assert "books/Книга-1-Оборот.md" in result
    assert "на третий день" in result
    assert "characters/kitan.md" in result


def test_reply_pipeline_includes_retrieved_book_canon_in_ai_prompt():
    import ast
    import inspect
    import bot

    tree = ast.parse(inspect.getsource(bot.respond))
    function = next(
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "respond"
    )
    lore_calls = [
        node for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "relevant_lore"
    ]
    assert len(lore_calls) == 1
    source = inspect.getsource(bot.respond)
    assert "КАНОНИЧЕСКИЕ МАТЕРИАЛЫ МИРА" in source
    assert "{canon}" in source


def test_load_lore_reads_nested_markdown_documents(tmp_path, monkeypatch):
    import bot

    books = tmp_path / "books"
    books.mkdir()
    (books / "chapter.md").write_text("# Первая глава\n\nКитан вошёл в Кагалот.", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("Это не книжный Markdown.", encoding="utf-8")
    monkeypatch.setattr(bot, "LORE_DIR", tmp_path)

    documents = bot.load_lore()

    assert documents == [("books/chapter.md", "# Первая глава\n\nКитан вошёл в Кагалот.")]

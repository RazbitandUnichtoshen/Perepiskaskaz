import asyncio
import json

import android_chat
import bot


def test_android_chat_persists_conversation_and_uses_reply_callback(tmp_path):
    async def run():
        seen = {}

        async def reply(text, history):
            seen["text"] = text
            seen["history"] = history
            return "И тебе доброго дня."

        result = await android_chat.process_chat_request(
            {"id": "0123456789abcdef", "owner_id": "270083159", "text": "Привет"},
            tmp_path, "270083159", reply,
        )
        assert result["status"] == "ok"
        assert result["reply"] == "И тебе доброго дня."
        assert seen["text"] == "Привет"
        assert [item["role"] for item in seen["history"]] == ["user"]
        history = android_chat.load_history(tmp_path)
        assert [item["role"] for item in history] == ["user", "assistant"]
        assert history[-1]["text"] == "И тебе доброго дня."
    asyncio.run(run())


def test_android_chat_rejects_non_owner_and_oversized_messages(tmp_path):
    async def reply(text, history):
        raise AssertionError("reply must not be called")

    async def run():
        wrong_owner = await android_chat.process_chat_request(
            {"id": "0123456789abcdef", "owner_id": "123", "text": "Привет"},
            tmp_path, "270083159", reply,
        )
        too_long = await android_chat.process_chat_request(
            {"id": "1123456789abcdef", "owner_id": "270083159", "text": "x" * 4001},
            tmp_path, "270083159", reply,
        )
        assert wrong_owner["status"] == "rejected"
        assert too_long["status"] == "rejected"
    asyncio.run(run())


def test_android_chat_failure_is_returned_without_corrupting_history(tmp_path):
    async def reply(text, history):
        raise RuntimeError("provider down")

    async def run():
        result = await android_chat.process_chat_request(
            {"id": "2123456789abcdef", "owner_id": "270083159", "text": "Что нового?"},
            tmp_path, "270083159", reply,
        )
        assert result["status"] == "error"
        history = android_chat.load_history(tmp_path)
        assert len(history) == 1
        assert history[0]["role"] == "user"
    asyncio.run(run())


def test_android_chat_recovers_from_corrupt_history_file(tmp_path):
    root, _, _, history_path = android_chat._paths(tmp_path)
    history_path.write_text("{broken", encoding="utf-8")
    assert android_chat.load_history(tmp_path) == []



def test_local_chat_context_does_not_repeat_the_current_user_message():
    history = [
        {"role": "user", "text": "Вчера мы говорили о старом мосте."},
        {"role": "assistant", "text": "Помню разговор о мосте."},
        {"role": "user", "text": "А что с ним стало?"},
    ]
    context = bot.format_android_chat_history("А что с ним стало?", history)
    assert "Вчера мы говорили о старом мосте." in context
    assert "Помню разговор о мосте." in context
    assert context.count("А что с ним стало?") == 0


def test_local_chat_context_keeps_all_prior_turns_when_current_is_not_appended():
    history = [
        {"role": "user", "text": "Мы остановились у рынка."},
        {"role": "assistant", "text": "Там пахло свежим хлебом."},
    ]
    context = bot.format_android_chat_history("Продолжай", history)
    assert "Мы остановились у рынка." in context
    assert "Там пахло свежим хлебом." in context



def test_local_chat_context_respects_zero_history_limit():
    history = [{"role": "user", "text": "Не должно попасть в контекст."}]
    assert bot.format_android_chat_history("Текущая реплика", history, limit=0) == ""



def test_dialogue_director_preserves_followups_and_corrections():
    follow_up = bot.android_dialogue_directive({"intent": "follow_up"})
    correction = bot.android_dialogue_directive({"intent": "correction"})
    assert "предыдущую мысль" in follow_up
    assert "не защищай прежний ошибочный ответ" in correction


def test_dialogue_director_handles_emotional_support_without_forcing_advice():
    directive = bot.android_dialogue_directive({"intent": "emotional_support"})
    assert "конкретные чувства" in directive
    assert "не выдавай советы без просьбы" in directive



def test_dialogue_director_keeps_safety_and_self_disclosure_grounded():
    crisis = bot.android_dialogue_directive({"intent": "crisis_support"})
    wellbeing = bot.android_dialogue_directive({"intent": "wellbeing"})
    assert "непосредственном риске" in crisis
    assert "состояние мира" in wellbeing

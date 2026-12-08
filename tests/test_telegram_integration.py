import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from types import SimpleNamespace

import bot


def test_on_message_persists_incoming_update_once_and_routes_to_respond(monkeypatch):
    saved = []
    archived = []
    responded = []

    message = SimpleNamespace(
        message_id=77,
        reply_to_message=None,
        text="Привет",
        reply_text=None,
    )
    user = SimpleNamespace(id=42, is_bot=False, username="traveller")
    chat = SimpleNamespace(id=42, type="private")
    update = SimpleNamespace(effective_message=message, effective_user=user, effective_chat=chat)
    context = SimpleNamespace(bot=SimpleNamespace(username="skaz", id=900))

    monkeypatch.setattr(bot, "register_private_contact", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda _: "Привет")
    monkeypatch.setattr(bot, "display", lambda _: "Путник")
    monkeypatch.setattr(bot, "extract_preferred_name", lambda *args, **kwargs: None)
    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: True)
    monkeypatch.setattr(bot, "has_memory_consent", lambda *args: True)
    monkeypatch.setattr(bot, "save_message", lambda *args: saved.append(args))
    monkeypatch.setattr(bot, "schedule_chat_archive_sync", lambda *args: archived.append(args))
    monkeypatch.setattr(bot, "count_unanalysed", lambda *args: 0)
    monkeypatch.setattr(bot, "count_person_unanalysed", lambda *args: 0)
    monkeypatch.setattr(bot, "is_bot_mentioned", lambda *args: False)
    monkeypatch.setattr(bot, "should_respond_to_message", lambda *args: True)

    async def fake_respond(*args):
        responded.append(args)

    monkeypatch.setattr(bot, "respond", fake_respond)
    bot.pending_name_prompts.clear()
    bot.dialogue_sessions.clear()
    bot.dialogue_context.clear()

    asyncio.run(bot.on_message(update, context))

    assert len(saved) == 1
    assert saved[0][0:5] == (42, 42, "Путник", "Привет", 77)
    assert archived == [(42, 42)]
    assert len(responded) == 1


def test_on_message_ignores_replayed_update_before_responding(monkeypatch):
    responded = []
    archived = []
    message = SimpleNamespace(message_id=78, reply_to_message=None, text="Повтор", reply_text=None)
    user = SimpleNamespace(id=43, is_bot=False, username="traveller")
    chat = SimpleNamespace(id=43, type="private")
    update = SimpleNamespace(effective_message=message, effective_user=user, effective_chat=chat)
    context = SimpleNamespace(bot=SimpleNamespace(username="skaz", id=900))

    monkeypatch.setattr(bot, "register_private_contact", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda _: "Повтор")
    monkeypatch.setattr(bot, "display", lambda _: "Путник")
    monkeypatch.setattr(bot, "extract_preferred_name", lambda *args, **kwargs: None)
    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: True)
    monkeypatch.setattr(bot, "has_memory_consent", lambda *args: True)
    monkeypatch.setattr(bot, "save_message", lambda *args: False)
    monkeypatch.setattr(bot, "schedule_chat_archive_sync", lambda *args: archived.append(args))
    monkeypatch.setattr(bot, "count_unanalysed", lambda *args: 0)
    monkeypatch.setattr(bot, "count_person_unanalysed", lambda *args: 0)
    monkeypatch.setattr(bot, "is_bot_mentioned", lambda *args: True)

    async def fake_respond(*args):
        responded.append(args)

    monkeypatch.setattr(bot, "respond", fake_respond)
    asyncio.run(bot.on_message(update, context))

    assert archived == []
    assert responded == []



def test_on_message_runs_real_respond_delivery_diary_and_archive(monkeypatch):
    events = []
    saved = []
    archived = []
    delivered = []

    class FakeMessage:
        message_id = 91
        reply_to_message = None
        text = "Привет, Сказ"

        async def reply_text(self, text):
            delivered.append(text)
            events.append("telegram_delivery")
            return SimpleNamespace(message_id=501)

    message = FakeMessage()
    user = SimpleNamespace(id=91, is_bot=False, username="traveller")
    chat = SimpleNamespace(id=91, type="private")
    update = SimpleNamespace(
        effective_message=message,
        effective_user=user,
        effective_chat=chat,
    )

    class FakeBot:
        username = "skaz"
        id = 900

        async def send_chat_action(self, *_args):
            return None

    context = SimpleNamespace(bot=FakeBot())

    monkeypatch.setattr(bot, "register_private_contact", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda _: "Привет, Сказ")
    monkeypatch.setattr(bot, "display", lambda _: "Путник")
    monkeypatch.setattr(bot, "extract_preferred_name", lambda *args, **kwargs: None)
    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: True)
    monkeypatch.setattr(bot, "has_memory_consent", lambda *args: True)

    def save_incoming(*args):
        saved.append(args)
        events.append("incoming_saved")
        return True

    monkeypatch.setattr(bot, "save_message", save_incoming)

    def archive_sync(*args):
        archived.append(args)
        events.append("archive_scheduled")

    monkeypatch.setattr(bot, "schedule_chat_archive_sync", archive_sync)
    monkeypatch.setattr(bot, "count_unanalysed", lambda *args: 0)
    monkeypatch.setattr(bot, "count_person_unanalysed", lambda *args: 0)
    monkeypatch.setattr(bot, "is_bot_mentioned", lambda *args: True)
    monkeypatch.setattr(bot, "should_respond_to_message", lambda *args: True)

    monkeypatch.setattr(bot, "get_recent_messages", lambda *args, **kwargs: [])
    monkeypatch.setattr(bot, "get_skaz_diary", lambda *args, **kwargs: [])
    monkeypatch.setattr(bot, "get_group_summary", lambda *args: None)
    monkeypatch.setattr(bot, "get_group_memory", lambda *args: {
        "events": [], "running_jokes": [], "shared_facts": [], "open_threads": [],
    })
    monkeypatch.setattr(bot, "get_latest_open_skaz_artifact_consultation", lambda *args: None)
    monkeypatch.setattr(bot, "_format_artifact_consultation_context", lambda *args: "")
    monkeypatch.setattr(bot, "is_superadmin_user", lambda *_args: False)
    monkeypatch.setattr(bot, "get_preferred_name", lambda *_args: None)
    monkeypatch.setattr(bot, "search_messages", lambda *args, **kwargs: [])
    monkeypatch.setattr(bot, "advance_living_world", lambda: {
        "snapshot": {"day_index": 7, "location": "Пинта", "weather": "дождь"},
        "adventure": {},
        "npc_life": {},
        "interworld_context": "",
        "life_ledger_context": "",
        "canon_history_context": "",
        "canon_scene_opportunity": "",
        "projects": [],
        "project_log": [],
    })
    for name in (
        "format_world_context", "format_interworld_context",
        "format_adventure_context", "format_npc_context",
        "format_projects_context", "format_continuity",
    ):
        monkeypatch.setattr(bot, name, lambda *args, **kwargs: "")
    monkeypatch.setattr(bot, "get_due_skaz_artifact_consultations", lambda *args: [])
    monkeypatch.setattr(bot, "is_shop_intent", lambda *_args: False)
    monkeypatch.setattr(bot, "relevant_lore", lambda *_args: "[книжный фрагмент]")
    monkeypatch.setattr(bot, "get_person_profile", lambda *args, **kwargs: None)
    monkeypatch.setattr(bot, "get_profile", lambda *args: None)
    monkeypatch.setattr(bot, "get_person_continuity", lambda *_args: {})
    monkeypatch.setattr(bot, "get_group_person_profiles", lambda *args, **kwargs: [])
    monkeypatch.setattr(bot, "build_skaz_system_prompt", lambda: "system")
    monkeypatch.setattr(bot, "analyze_message", lambda *args, **kwargs: {
        "can_handle_offline": True,
        "intent": "greeting",
        "act": "reply",
        "confidence": 0.99,
        "strategy": "deterministic",
        "mood": "neutral",
        "reason": "simple greeting",
    })
    monkeypatch.setattr(bot, "core_respond", lambda *args, **kwargs: "Здравствуй. Рад тебя слышать.")
    monkeypatch.setattr(bot, "record_diagnostic", lambda *args, **kwargs: None)
    monkeypatch.setattr(bot, "record_canon_stories_from_reply", lambda *args: events.append("canon_recorded"))
    monkeypatch.setattr(bot, "save_skaz_diary", lambda *args, **kwargs: events.append("diary_saved"))
    monkeypatch.setattr(bot, "split_telegram_message", lambda text, *args, **kwargs: [text])
    monkeypatch.setattr(bot, "OPENROUTER_ENABLED", True)

    bot.pending_name_prompts.clear()
    bot.dialogue_sessions.clear()
    bot.dialogue_context.clear()

    asyncio.run(bot.on_message(update, context))

    assert len(saved) == 1
    assert saved[0][0:5] == (91, 91, "Путник", "Привет, Сказ", 91)
    assert delivered == ["Здравствуй. Рад тебя слышать."]
    assert events.index("telegram_delivery") < events.index("canon_recorded")
    assert events.index("canon_recorded") < events.index("diary_saved")
    assert events.index("diary_saved") < len(events) - 1
    assert len(archived) == 2  # incoming message and delivered reply

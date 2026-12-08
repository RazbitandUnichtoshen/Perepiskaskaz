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

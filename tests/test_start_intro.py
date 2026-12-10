import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bot


def test_public_start_is_cautious_and_does_not_disclose_identity_or_theft(monkeypatch):
    delivered = []

    async def reply_text(message):
        delivered.append(message)

    update = SimpleNamespace(
        effective_user=SimpleNamespace(id=123, is_bot=False),
        effective_chat=SimpleNamespace(id=123, type="private"),
        effective_message=SimpleNamespace(reply_text=reply_text),
    )

    monkeypatch.setattr(bot, "register_private_contact", lambda *args: None)
    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: None)
    monkeypatch.setattr(bot, "is_superadmin_user", lambda _user: False)
    monkeypatch.setattr(bot, "has_memory_consent", lambda *args: False)
    monkeypatch.setattr(bot, "schedule_chat_archive_sync", lambda *args: None)

    asyncio.run(bot.start(update, SimpleNamespace()))

    assert delivered == [bot.PUBLIC_START_GREETING]
    greeting = delivered[0].casefold()
    assert "кто ты" in greeting
    assert "откуда узнал" in greeting
    for secret in ("кагалот", "сквозник", "украл", "амулет", "я — сказ", "меня зовут"):
        assert secret not in greeting


def test_shared_prompt_enforces_text_only_and_gradual_first_contact():
    prompt = bot.build_skaz_system_prompt().casefold()
    assert "ты читаешь входящие сообщения и отвечаешь текстом" in prompt
    assert "не видишь собеседника" in prompt
    assert "первое знакомство" in prompt
    assert "доверие растёт постепенно" in prompt
    assert "не добавляй авторских ремарок" in prompt

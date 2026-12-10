import asyncio

import bot


def test_local_chat_adapter_uses_the_canonical_handler_without_telegram_registration(monkeypatch):
    captured = {}
    monkeypatch.setattr(bot, "SUPERADMIN_TELEGRAM_ID", "270083159")
    monkeypatch.setattr(bot, "register_private_contact",
                        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("local chat must not register Telegram contact")))
    monkeypatch.setattr(bot, "ensure_memory_default", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(bot, "has_memory_consent", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(bot, "save_message",
                        lambda *args, **_kwargs: captured.setdefault("saved_message", args))
    monkeypatch.setattr(bot, "schedule_chat_archive_sync", lambda *_args, **_kwargs: False)
    monkeypatch.setattr(bot, "count_unanalysed", lambda *_args, **_kwargs: 0)
    monkeypatch.setattr(bot, "count_person_unanalysed", lambda *_args, **_kwargs: 0)

    async def fake_respond(update, context):
        captured["update"] = update
        captured["bot"] = context.bot
        await context.bot.send_chat_action(update.effective_chat.id, "typing")
        await update.effective_message.reply_text("Ответ из общего обработчика.")

    monkeypatch.setattr(bot, "respond", fake_respond)

    answer = asyncio.run(bot.process_local_chat_message("Проверка общей логики"))
    update = captured["update"]
    assert answer == "Ответ из общего обработчика."
    assert update.effective_chat.type == "private"
    assert update.effective_message.is_local_chat is True
    assert update.effective_message.message_id < 0
    assert captured["bot"].username == "skaz_local"
    assert captured["saved_message"][3] == "Проверка общей логики"


def test_local_chat_history_merges_user_and_skaz_turns_in_time_order(monkeypatch):
    monkeypatch.setattr(bot, "SUPERADMIN_TELEGRAM_ID", "270083159")
    monkeypatch.setattr(bot, "ensure_memory_default", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(bot, "get_recent_messages", lambda *_args, **_kwargs: [
        {"id": 2, "created_at": "2026-12-09T10:02:00+00:00", "message": "Второе сообщение"},
        {"id": 1, "created_at": "2026-12-09T10:00:00+00:00", "message": "Первое сообщение"},
    ])
    monkeypatch.setattr(bot, "get_skaz_diary", lambda *_args, **_kwargs: [
        {"created_at": "2026-12-09T10:01:00+00:00", "reply": "Ответ Сказа"},
    ])
    history = bot.local_chat_history()
    assert [item["role"] for item in history] == ["user", "assistant", "user"]
    assert [item["text"] for item in history] == [
        "Первое сообщение", "Ответ Сказа", "Второе сообщение",
    ]


def test_legacy_android_json_history_migrates_to_sqlite_only_once(monkeypatch):
    monkeypatch.setattr(bot, "SUPERADMIN_TELEGRAM_ID", "270083159")
    messages = []
    replies = []
    consent_calls = []
    monkeypatch.setattr(
        bot, "ensure_memory_default",
        lambda *args, **_kwargs: consent_calls.append(args) or True,
    )
    monkeypatch.setattr(bot, "get_recent_messages", lambda *_args, **_kwargs: list(messages))
    monkeypatch.setattr(bot, "get_skaz_diary", lambda *_args, **_kwargs: list(replies))

    def save_message(chat, user, name, message, message_id, created):
        messages.append({
            "id": len(messages) + 1, "created_at": created,
            "message": message, "display_name": name,
        })
        return True

    def save_diary(chat, reply, created, user_id=None):
        replies.append({"reply": reply, "created_at": created})

    monkeypatch.setattr(bot, "save_message", save_message)
    monkeypatch.setattr(bot, "save_skaz_diary", save_diary)
    legacy = [
        {"role": "user", "text": "Старое сообщение", "created_at": "2026-12-08T10:00:00+00:00"},
        {"role": "assistant", "text": "Старый ответ", "created_at": "2026-12-08T10:00:01+00:00"},
    ]
    first = bot.import_legacy_local_chat_history(legacy)
    second = bot.import_legacy_local_chat_history(legacy)
    assert len(first) == 2
    assert second == first
    assert len(messages) == 1
    assert len(replies) == 1
    assert messages[0]["id"] == 1
    assert consent_calls[0][3] == "2026-12-08T10:00:00+00:00"


def test_windows_and_android_local_chats_delegate_to_one_python_handler():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    desktop = (root / "desktop" / "skaz_desktop.py").read_text(encoding="utf-8")
    android = (root / "android_entry.py").read_text(encoding="utf-8")
    assert "self.chat_bot.process_local_chat_message(content)" in desktop
    assert "bot_module.process_local_chat_message" in android
    assert "self.chat_bot.on_message(update,context)" not in desktop
    assert "bot_module.reply_to_android_chat" not in android


def test_windows_local_chat_clears_telegram_token_and_uses_shared_bootstrap():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    desktop = (root / "desktop" / "skaz_desktop.py").read_text(encoding="utf-8")
    worker = desktop[desktop.index("def _chat_engine_worker"):desktop.index("def _ensure_chat_engine")]
    assert '"TELEGRAM_BOT_TOKEN":""' in worker
    assert '"SKAZ_CREATIVE_DIR":str(BASE/"creative")' in worker
    assert "initialize_local_chat_runtime(" in worker
    assert "process_local_chat_message(content)" in desktop

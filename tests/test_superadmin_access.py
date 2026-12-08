from types import SimpleNamespace

import bot


def test_configured_superadmin_username_is_recognized_case_insensitively(monkeypatch):
    monkeypatch.setattr(bot, "SUPERADMIN_TELEGRAM_ID", "")
    monkeypatch.setattr(bot, "SUPERADMIN_USERNAME", "mkb10_f60_1")
    assert bot.is_superadmin_user(SimpleNamespace(id=123, username="MKB10_F60_1"))
    assert not bot.is_superadmin_user(SimpleNamespace(id=124, username="someone_else"))
    assert not bot.is_superadmin_user(None)


def test_configured_telegram_id_overrides_username_bootstrap(monkeypatch):
    monkeypatch.setattr(bot, "SUPERADMIN_USERNAME", "mkb10_f60_1")
    monkeypatch.setattr(bot, "SUPERADMIN_TELEGRAM_ID", "987654321")
    assert bot.is_superadmin_user(SimpleNamespace(id=987654321, username="renamed_account"))
    assert not bot.is_superadmin_user(SimpleNamespace(id=123, username="mkb10_f60_1"))


def _command_update(command, chat_type="group", user_id=123):
    chat = SimpleNamespace(id=user_id if chat_type == "private" else -100123, type=chat_type)
    user = SimpleNamespace(id=user_id, username="ordinary_user", is_bot=False)
    message = SimpleNamespace(text=command, message_id=10)
    return SimpleNamespace(effective_chat=chat, effective_user=user, effective_message=message)


def test_ordinary_participant_cannot_execute_owner_commands(monkeypatch):
    import asyncio
    from telegram.ext import ApplicationHandlerStop

    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda message: "")
    monkeypatch.setattr(bot, "is_superadmin_user", lambda user: False)
    update = _command_update("/world")
    try:
        asyncio.run(bot.owner_only_commands(update, SimpleNamespace()))
    except ApplicationHandlerStop:
        pass
    else:
        raise AssertionError("ordinary participant must not reach owner command handlers")


def test_private_start_is_the_only_command_routed_to_ordinary_users(monkeypatch):
    import asyncio
    from telegram.ext import ApplicationHandlerStop

    called = []
    async def fake_start(update, context):
        called.append(update.effective_user.id)

    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda message: "")
    monkeypatch.setattr(bot, "is_superadmin_user", lambda user: False)
    monkeypatch.setattr(bot, "start", fake_start)
    update = _command_update("/start", chat_type="private")
    try:
        asyncio.run(bot.owner_only_commands(update, SimpleNamespace()))
    except ApplicationHandlerStop:
        pass
    else:
        raise AssertionError("/start must stop before owner command handlers")
    assert called == [123]


def test_owner_command_passes_through_to_registered_handler(monkeypatch):
    import asyncio

    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda message: "")
    monkeypatch.setattr(bot, "is_superadmin_user", lambda user: True)
    update = _command_update("/world", user_id=987654321)
    assert asyncio.run(bot.owner_only_commands(update, SimpleNamespace())) is None


def test_private_users_can_pause_and_resume_only_their_own_proactive_messages(monkeypatch):
    import asyncio
    from telegram.ext import ApplicationHandlerStop

    called = []
    async def fake_quiet(update, context):
        called.append(("quiet", update.effective_chat.id))
    async def fake_wake(update, context):
        called.append(("wake", update.effective_chat.id))

    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda message: "")
    monkeypatch.setattr(bot, "is_superadmin_user", lambda user: False)
    monkeypatch.setattr(bot, "quiet_cmd", fake_quiet)
    monkeypatch.setattr(bot, "wake_cmd", fake_wake)
    for command in ("/quiet", "/wake"):
        update = _command_update(command, chat_type="private", user_id=321)
        try:
            asyncio.run(bot.owner_only_commands(update, SimpleNamespace()))
        except ApplicationHandlerStop:
            pass
        else:
            raise AssertionError("private preference commands must stop before owner handlers")
    assert called == [("quiet", 321), ("wake", 321)]


def test_ordinary_group_members_cannot_use_private_proactive_controls(monkeypatch):
    import asyncio
    from telegram.ext import ApplicationHandlerStop

    called = []
    async def fake_quiet(update, context):
        called.append("quiet")

    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda message: "")
    monkeypatch.setattr(bot, "is_superadmin_user", lambda user: False)
    monkeypatch.setattr(bot, "quiet_cmd", fake_quiet)
    update = _command_update("/quiet", chat_type="group", user_id=321)
    try:
        asyncio.run(bot.owner_only_commands(update, SimpleNamespace()))
    except ApplicationHandlerStop:
        pass
    else:
        raise AssertionError("group members must not control private proactive settings")
    assert called == []



def test_ordinary_participants_can_request_privacy_notice_in_private_and_group(monkeypatch):
    import asyncio
    from telegram.ext import ApplicationHandlerStop

    called = []

    async def fake_privacy(update, context):
        called.append(update.effective_chat.type)

    monkeypatch.setattr(bot, "ensure_memory_default", lambda *args: None)
    monkeypatch.setattr(bot, "message_content", lambda message: "")
    monkeypatch.setattr(bot, "is_superadmin_user", lambda user: False)
    monkeypatch.setattr(bot, "privacy_cmd", fake_privacy)

    for chat_type in ("private", "group"):
        update = _command_update("/privacy", chat_type=chat_type, user_id=321)
        try:
            asyncio.run(bot.owner_only_commands(update, SimpleNamespace()))
        except ApplicationHandlerStop:
            pass
        else:
            raise AssertionError("privacy notice must stop before owner command handlers")

    assert called == ["private", "group"]



def test_privacy_notice_discloses_external_processing_and_does_not_claim_secret_filtering():
    import asyncio

    sent = []

    class Message:
        async def reply_text(self, text):
            sent.append(text)

    update = SimpleNamespace(effective_message=Message())
    asyncio.run(bot.privacy_cmd(update, SimpleNamespace()))

    assert len(sent) == 1
    assert "OpenRouter" in sent[0]
    assert "Не отправляй сюда пароли, ключи, коды" in sent[0]
    assert "не сохраняются" not in sent[0]

from pathlib import Path
import asyncio
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import android_entry


def read_source(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


def test_chat_activity_starts_local_runtime_without_telegram_token():
    source = read_source(
        "android-manager/app/src/main/java/com/skaz/manager/ChatActivity.java"
    )
    assert "ACTION_LOCAL_CHAT" in source
    assert "CredentialStore.get(this, \"telegram_token\")" not in source
    assert "startForegroundService(service)" in source or "startService(service)" in source


def test_runtime_service_has_separate_local_and_telegram_entrypoints():
    source = read_source(
        "android-manager/app/src/main/java/com/skaz/manager/BotRuntimeService.java"
    )
    assert "ACTION_LOCAL_CHAT" in source
    assert 'callAttr(\n                        "run_local_chat"' in source
    assert 'callAttr(\n                        "run_bot"' in source
    assert "if (!localOnly && (telegram == null || telegram.trim().isEmpty()))" in source
    assert 'String telegram = localOnly ? "" : CredentialStore.get(this, "telegram_token");' in source
    assert 'String openRouter = readOptionalCredential("openrouter_key");' in source
    assert 'String githubToken = localOnly ? "" : readOptionalCredential("github_diagnostics_token");' in source
    assert "private String readOptionalCredential(String name)" in source


def test_local_entrypoint_clears_telegram_token_and_never_calls_bot_main():
    source = read_source("android_entry.py")
    local = source[source.index("def run_local_chat("):]
    assert 'os.environ["TELEGRAM_BOT_TOKEN"] = ""' in local
    assert "serve_local_chat(bot, data)" in local
    assert "bot.main()" not in local
    assert "run_polling" not in local


def test_local_chat_loop_uses_only_private_ipc_callback():
    calls = []

    class FakeBot:
        SUPERADMIN_TELEGRAM_ID = "owner-1"
        reply_to_android_chat = object()
        record_diagnostic = object()

        async def android_chat_loop(self, data_dir, owner_id, callback, diagnostic=None):
            calls.append(("chat", data_dir, owner_id, callback, diagnostic))

        async def living_world_loop(self, app):
            calls.append(("world", app))

    fake = FakeBot()
    asyncio.run(android_entry.serve_local_chat(fake, "/private/app/data"))
    assert calls == [
        ("chat", "/private/app/data", "owner-1",
         fake.reply_to_android_chat, fake.record_diagnostic),
        ("world", None),
    ]


def test_chat_mode_switch_is_explicit_in_main_activity():
    source = read_source(
        "android-manager/app/src/main/java/com/skaz/manager/MainActivity.java"
    )
    assert "service.setAction(BotRuntimeService.ACTION_TELEGRAM_BOT)" in source
    assert "ACTION_LOCAL_CHAT.equals(currentMode)" in source



def test_bot_startup_refreshes_creative_docs_without_undefined_global():
    source = read_source("bot.py")
    assert "from creative_context import relevant_creative, refresh_creative_docs" in source
    assert "creative_docs = refresh_creative_docs()" in source
    assert "len(CREATIVE_DOCS)" not in source


def test_android_chat_does_not_force_a_new_story_for_generic_life_questions():
    source = read_source("bot.py")
    start = source.index("async def reply_to_android_chat")
    end = source.index("\ndef build_skaz_system_prompt", start)
    callback = source[start:end]
    assert "allow_new=False" in callback



def test_opening_chat_does_not_change_an_already_running_service_mode():
    source = read_source(
        "android-manager/app/src/main/java/com/skaz/manager/BotRuntimeService.java"
    )
    alive_check = source.index("if (pythonThread != null && pythonThread.isAlive())")
    mode_change = source.index("localChatOnly = ACTION_LOCAL_CHAT.equals(action)")
    assert alive_check < mode_change


def test_boot_receiver_never_restores_local_chat_as_a_telegram_service():
    source = read_source(
        "android-manager/app/src/main/java/com/skaz/manager/BootReceiver.java"
    )
    assert "service.setAction(BotRuntimeService.ACTION_TELEGRAM_BOT)" in source

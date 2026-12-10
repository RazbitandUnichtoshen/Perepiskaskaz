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


def test_android_chat_ui_does_not_embed_a_telegram_user_identifier():
    source = read_source(
        "android-manager/app/src/main/java/com/skaz/manager/ChatActivity.java"
    )
    assert "OWNER_ID" not in source
    assert 'request.put("owner_id"' not in source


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


def test_local_chat_loop_uses_shared_private_ipc_and_background_state():
    calls = []

    class FakeBot:
        SUPERADMIN_TELEGRAM_ID = "owner-1"
        process_local_chat_message = object()
        record_diagnostic = object()
        local_chat_history = object()
        import_legacy_local_chat_history = object()

        async def android_chat_loop(
            self, data_dir, owner_id, callback, diagnostic=None,
            history_loader=None, history_migrator=None,
        ):
            calls.append((
                "chat", data_dir, owner_id, callback, diagnostic,
                history_loader, history_migrator,
            ))

        async def living_world_loop(self, app):
            calls.append(("world", app))

        async def memory_analysis_recovery_loop(self):
            calls.append(("memory",))

    fake = FakeBot()
    asyncio.run(android_entry.serve_local_chat(fake, "/private/app/data"))
    assert calls == [
        ("chat", "/private/app/data", "owner-1",
         fake.process_local_chat_message, fake.record_diagnostic,
         fake.local_chat_history, fake.import_legacy_local_chat_history),
        ("world", None),
        ("memory",),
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


def test_local_chat_uses_the_shared_dialogue_director_and_no_second_prompt_builder():
    source = read_source("bot.py")
    assert "async def reply_to_android_chat" not in source
    assert "dialogue_response_directive(dialogue_decision)" in source
    assert "generic_smalltalk" in source
    assert "process_local_chat_message" in source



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

def test_boot_receiver_autostart_does_not_require_optional_openrouter_key():
    source = read_source(
        "android-manager/app/src/main/java/com/skaz/manager/BootReceiver.java"
    )
    assert 'CredentialStore.get(context, "telegram_token")' in source
    assert "telegramToken == null || telegramToken.trim().isEmpty()" in source
    assert 'CredentialStore.get(context, "openrouter_key")' not in source


def test_android_local_chat_uses_the_same_core_bootstrap_as_windows():
    source = read_source("android_entry.py")
    local = source[source.index("def run_local_chat("):]
    assert "initialize_local_chat_runtime(" in local
    assert 'os.environ["TELEGRAM_BOT_TOKEN"] = ""' in local
    assert "run_bot(" not in local

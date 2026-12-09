import asyncio
import json

import android_chat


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

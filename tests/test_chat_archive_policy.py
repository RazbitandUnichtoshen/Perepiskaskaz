import asyncio
import os
from unittest.mock import AsyncMock, patch

import bot


class TestChatArchivePolicy:
    def setup_method(self):
        bot.archive_sync_tasks.clear()
        bot.archive_sync_dirty.clear()
        bot.archive_sync_user_ids.clear()
        bot.archive_sync_last_upload.clear()

    def test_sync_uploads_chat_snapshot_when_private_repo_token_is_present(self):
        records = [{"role": "user", "speaker": "Путник", "time": "2026-12-08T10:00:00Z", "text": "Привет"}]
        with patch.dict(os.environ, {"SKAZ_GITHUB_TOKEN": "test-token", "SKAZ_ARCHIVE_ENABLED": "1"}):
            with patch.object(bot, "get_chat_archive_records", return_value=records) as get_records, \
                 patch.object(bot, "upload_chat_conversation", new_callable=AsyncMock, return_value=True) as upload:
                assert asyncio.run(bot.sync_chat_archive(12345, 12345)) is True
        get_records.assert_called_once_with(12345)
        upload.assert_awaited_once_with("test-token", 12345, records)

    def test_sync_is_disabled_without_token_or_explicitly_disabled(self):
        with patch.dict(os.environ, {"SKAZ_GITHUB_TOKEN": "", "SKAZ_ARCHIVE_ENABLED": "1"}):
            with patch.object(bot, "get_chat_archive_records", side_effect=AssertionError("must not read transcript")):
                assert asyncio.run(bot.sync_chat_archive(12345, 12345)) is False
        with patch.dict(os.environ, {"SKAZ_GITHUB_TOKEN": "test-token", "SKAZ_ARCHIVE_ENABLED": "0"}):
            with patch.object(bot, "get_chat_archive_records", side_effect=AssertionError("must not read transcript")):
                assert asyncio.run(bot.sync_chat_archive(12345, 12345)) is False

    def test_scheduler_debounces_and_runs_one_worker_per_chat(self):
        async def scenario():
            with patch.object(bot, "ARCHIVE_SYNC_DEBOUNCE_SECONDS", 0.01), \
                 patch.object(bot, "ARCHIVE_SYNC_MIN_INTERVAL_SECONDS", 0.01), \
                 patch.object(bot, "get_chat_archive_last_upload", return_value=0.0), \
                 patch.object(bot, "set_chat_archive_last_upload") as save_upload, \
                 patch.object(bot, "sync_chat_archive", new_callable=AsyncMock, return_value=True) as sync:
                assert bot.schedule_chat_archive_sync(12345, 12345) is True
                first = bot.archive_sync_tasks[12345]
                assert bot.schedule_chat_archive_sync(12345, 12345) is True
                assert bot.archive_sync_tasks[12345] is first
                await first
                sync.assert_awaited_once_with(12345, 12345)
                save_upload.assert_called_once()
            assert 12345 not in bot.archive_sync_tasks
            assert 12345 not in bot.archive_sync_dirty
        asyncio.run(scenario())

    def test_diagnostics_upload_remains_separate(self):
        assert callable(bot.upload_diagnostics)


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__]))

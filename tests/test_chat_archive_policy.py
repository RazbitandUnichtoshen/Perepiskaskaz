import asyncio
from unittest.mock import patch

import bot


class TestChatArchivePolicy:
    def setup_method(self):
        bot.archive_sync_tasks.clear()
        bot.archive_sync_dirty.clear()
        bot.archive_sync_user_ids.clear()
        bot.archive_sync_last_upload.clear()

    def test_sync_never_reads_or_uploads_transcripts_even_with_github_token(self):
        with patch.dict("os.environ", {"SKAZ_GITHUB_TOKEN": "test-token", "SKAZ_ARCHIVE_ENABLED": "1"}):
            with patch.object(bot, "get_chat_archive_records", side_effect=AssertionError("transcript must remain local")), \
                 patch.object(bot, "upload_diagnostics", side_effect=AssertionError("diagnostics are unrelated")), \
                 patch("diagnostics.upload_chat_conversation", side_effect=AssertionError("must never upload")):
                assert asyncio.run(bot.sync_chat_archive(12345, 12345)) is False

    def test_scheduler_never_creates_background_tasks(self):
        async def scenario():
            assert bot.schedule_chat_archive_sync(12345, 12345) is False
            await asyncio.sleep(0)
            assert bot.archive_sync_tasks == {}
            assert bot.archive_sync_dirty == set()
            assert bot.archive_sync_user_ids == {}
        asyncio.run(scenario())

    def test_diagnostics_upload_remains_separate(self):
        assert callable(bot.upload_diagnostics)


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__]))

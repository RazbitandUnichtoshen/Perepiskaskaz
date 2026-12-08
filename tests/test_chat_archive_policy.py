import asyncio
import os
import unittest
from unittest.mock import patch

import bot


class ChatArchivePolicyTests(unittest.TestCase):
    def setUp(self):
        bot.archive_sync_tasks.clear()

    def test_chat_archive_upload_is_disabled_even_with_github_token(self):
        with patch.dict(os.environ, {"SKAZ_GITHUB_TOKEN": "test-token"}):
            with patch.object(
                bot, "get_recent_messages",
                side_effect=AssertionError("conversation text must not be read for GitHub upload"),
            ), patch.object(
                bot, "get_chat_diary",
                side_effect=AssertionError("assistant transcript must not be read for GitHub upload"),
            ):
                self.assertIs(asyncio.run(bot.sync_chat_archive(12345, 12345)), False)
                self.assertIs(bot.schedule_chat_archive_sync(12345, 12345), False)
        self.assertEqual(bot.archive_sync_tasks, {})

    def test_diagnostics_upload_remains_separate(self):
        self.assertTrue(callable(bot.upload_diagnostics))


if __name__ == "__main__":
    unittest.main()

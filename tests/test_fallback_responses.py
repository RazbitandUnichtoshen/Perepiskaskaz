import unittest

from fallback_responses import ordinary_fallback


class FallbackResponsesTests(unittest.TestCase):
    def test_uses_offline_core_before_generic_fallback(self):
        answer = ordinary_fallback(10, "Кто ты?")
        self.assertIn("Сказ", answer)
        self.assertIn("Кагалоте", answer)

    def test_storage_search_is_used_only_when_chat_memory_is_enabled(self):
        calls = []
        def search(chat_id, query, limit=5):
            calls.append((chat_id, query, limit))
            return [{
                "created_at": "2026-12-01",
                "display_name": "Участник",
                "message": "Мы уже обсуждали старый мост.",
                "telegram_message_id": 42,
            }]
        answer = ordinary_fallback(
            7, "старый мост",
            search_messages_fn=search,
            is_enabled_fn=lambda chat_id: True,
        )
        self.assertEqual(len(calls), 1)
        self.assertIn("старый мост", answer)

    def test_storage_search_is_not_used_when_chat_memory_is_disabled(self):
        calls = []
        answer = ordinary_fallback(
            7, "старый мост",
            search_messages_fn=lambda *args, **kwargs: calls.append(args) or [],
            is_enabled_fn=lambda chat_id: False,
        )
        self.assertEqual(calls, [])
        self.assertTrue(answer)

    def test_personal_reply_history_is_optional_and_scoped_by_user(self):
        calls = []
        def diary(chat_id, limit=8, user_id=None):
            calls.append((chat_id, limit, user_id))
            return [{"reply": "Я вчера чинил фонарь."}]
        answer = ordinary_fallback(
            7, "расскажи дальше",
            user_id=123,
            get_skaz_diary_fn=diary,
        )
        self.assertEqual(calls, [(7, 8, 123)])
        self.assertTrue(answer)


if __name__ == "__main__":
    unittest.main()

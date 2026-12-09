import unittest

import fallback_responses
from fallback_responses import ordinary_fallback


class FallbackResponsesTests(unittest.TestCase):
    def test_uses_offline_core_before_generic_fallback(self):
        answer = ordinary_fallback(10, "Кто ты?")
        self.assertIn("Сказ", answer)
        self.assertTrue(any(place in answer for place in ("Кагалоте", "Кагалота")))

    def test_kagalot_news_uses_world_state_or_honest_no_news_reply(self):
        answer = ordinary_fallback(
            10, "Что нового в Кагалоте?",
            life_state={"location": "Соляной ряд", "weather": "снег", "adventure": "На рынке сегодня шумно."},
        )
        self.assertIn("Кагалоте", answer)
        self.assertIn("соляном ряду", answer.lower())
        self.assertIn("На рынке", answer)

    def test_scandik_question_gets_specific_in_character_unknown_answer(self):
        answer = ordinary_fallback(10, "Чем там Скандик занимается?")
        self.assertIn("Скандика", answer)
        self.assertIn("вестей", answer)
        self.assertNotIn("что именно произошло", answer)

    def test_how_are_you_small_talk_matches_natural_wording(self):
        answer = ordinary_fallback(10, "Ха-ха, всё хорошо, как у тебя дела?")
        self.assertIn("жив-здоров", answer)
        self.assertNotIn("подробнее", answer)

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



def test_dialogue_seed_is_passed_to_offline_core(monkeypatch):
    calls = []

    def fake_core(message, **kwargs):
        calls.append((message, kwargs))
        return "Ответ ядра."

    monkeypatch.setattr(fallback_responses, "core_respond", fake_core)
    answer = ordinary_fallback(42, "Привет!", seed="dialogue-turn-17")
    assert answer == "Ответ ядра."
    assert calls[0][1]["variant_seed"] == "dialogue-turn-17"

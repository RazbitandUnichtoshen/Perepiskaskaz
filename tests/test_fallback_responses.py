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



def test_contextual_followup_fallback_keeps_the_previous_thread_without_inventing():
    answer = ordinary_fallback(
        12, "А почему именно он?",
        context_text="Собеседник: Кто построил башню?\nСказ: Башню построил мастер Орден.",
    )
    assert "мастер Орден" in answer
    assert "не стану выдумывать" in answer or "нет" in answer


def test_correction_fallback_accepts_the_user_repair_without_defensiveness():
    answer = ordinary_fallback(
        12, "Нет, я имел в виду другую башню.",
        context_text="Собеседник: Расскажи о башне.\nСказ: Ты говоришь о Счётной башне.",
    )
    assert "Поправку принял" in answer or "свернул не туда" in answer


def test_disagreement_fallback_does_not_agree_automatically():
    answer = ordinary_fallback(
        12, "Нет, я не согласен.",
        context_text="Собеседник: Это опасно.\nСказ: Думаю, это безопасно.",
    )
    assert "не буду упираться" in answer or "слишком уверенно" in answer


def test_contextual_advice_fallback_does_not_ask_the_user_to_repeat_the_story():
    answer = ordinary_fallback(
        12, "Что мне делать?",
        context_text="Собеседник: Я откладываю важную работу и уже боюсь сорвать срок.\nСказ: Понимаю.",
    )
    assert "не буду заставлять повторять" in answer.casefold() or "не просить пересказывать" in answer.casefold()
    assert "не хватает самой ситуации" not in answer.lower()


def test_contextual_support_fallback_remembers_the_disclosed_context():
    answer = ordinary_fallback(
        12, "Мне всё ещё тяжело.",
        context_text="Собеседник: Вчера я рассказал о тяжёлой утрате.\nСказ: Я слушаю.",
    )
    assert any(term in answer.casefold() for term in ("повторять", "не забыл", "заново"))

def test_explicit_philosophical_questions_get_personal_offline_reflections():
    cases = (
        ("Как ты думаешь, в чём смысл жизни?", "смысл"),
        ("Что такое свобода?", "свобод"),
        ("Что важнее — правда или милосердие?", "правд"),
        ("Чему учит история?", "история"),
        ("Зачем людям искусство?", "искусств"),
        ("Можно ли считать сознание просто сложной работой мозга?", "сознани"),
    )
    for message, expected in cases:
        answer = ordinary_fallback(77, message)
        expected_terms = expected if isinstance(expected, tuple) else (expected,)
        assert any(term in answer.casefold() for term in expected_terms), (message, answer)
        assert "как искусственный интеллект" not in answer.casefold()
        assert "чем могу помочь" not in answer.casefold()


def test_reflective_offline_answers_vary_without_losing_the_question():
    answers = {
        ordinary_fallback(77, "Как ты думаешь, в чём смысл жизни?", seed=f"reflection-{index}")
        for index in range(24)
    }
    assert len(answers) >= 2
    assert all("смысл" in answer.casefold() for answer in answers)


def test_reflective_fallback_does_not_guess_at_factual_science_questions():
    world = {
        "location": "Соляной ряд",
        "weather": "мелкий дождь",
        "adventure": "Проверяю следы старого посыльного.",
    }
    answer = ordinary_fallback(
        77, "Как ты думаешь, сколько градусов на поверхности Солнца?",
        life_state=world,
    )
    assert "готовая цель" not in answer.casefold()
    assert "смысл жизни" not in answer.casefold()
    assert "жив-здоров" not in answer.casefold()
    assert "мелкий дождь" not in answer.casefold()
    assert any(term in answer.casefold() for term in ("не уверен", "не хватает", "не хочу гадать"))



def test_personal_offline_reflections_cover_trust_curiosity_and_memory():
    cases = (
        ("Можно ли доверять человеку после ошибки?", "довер"),
        ("Почему обещания так важны?", "обещ"),
        ("Любопытство — это хорошо или опасно?", "любопыт"),
        ("Что такое смелость?", "смел"),
        ("Что такое память?", "память"),
        ("Справедливо ли всегда относиться ко всем одинаково?", "справедлив"),
        ("Что делает картину красивой?", ("красот", "искусств")),
    )
    for message, expected in cases:
        answer = ordinary_fallback(78, message)
        expected_terms = expected if isinstance(expected, tuple) else (expected,)
        assert any(term in answer.casefold() for term in expected_terms), (message, answer)
        assert "как искусственный интеллект" not in answer.casefold()


def test_curiosity_reflection_varies_without_losing_its_topic():
    answers = {
        ordinary_fallback(78, "Что такое любопытство?", seed=f"curiosity-{index}")
        for index in range(24)
    }
    assert len(answers) >= 2
    assert all("любопыт" in answer.casefold() for answer in answers)



def test_unknown_offline_fallback_refers_to_the_actual_message_instead_of_random_banter():
    answer = ordinary_fallback(501, "Можешь объяснить, что произойдёт при запуске старого механизма?")
    assert "старого механизма" in answer
    assert "не хочу гадать" in answer.casefold()
    assert "Я слушаю. Продолжай" not in answer


def test_unknown_followup_fallback_keeps_the_previous_thread_visible():
    answer = ordinary_fallback(
        501,
        "А если механизм сломается?",
        context_text="Собеседник: Мы говорили о старых часах.\nСказ: Я проверяю их пружину.",
    )
    assert "пружину" in answer
    assert "механизм сломается" in answer



def test_short_unknown_fallback_refers_to_the_actual_words():
    answer = ordinary_fallback(502, "Синхронизация?")
    assert "синхронизация" in answer.casefold()
    assert "Я слушаю. Продолжай" not in answer


def test_reflective_fallback_recognizes_natural_question_forms():
    cases = (
        ("Свобода — это иллюзия?", "свобод"),
        ("Может ли человек измениться?", "человек"),
        ("Разве время лечит?", "время"),
        ("Что значит быть смелым?", "смел"),
    )
    for message, expected in cases:
        answer = ordinary_fallback(79, message, seed="natural-question")
        assert expected in answer.casefold(), (message, answer)
        assert "не хочу гадать" not in answer.casefold()

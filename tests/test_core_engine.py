import unittest

from core_engine import respond


class OfflineCoreTests(unittest.TestCase):
    def test_greeting_is_russian_and_nonempty(self):
        answer = respond("Привет, Сказ!")
        self.assertTrue(answer)
        self.assertIn("Привет", answer)
        self.assertNotIn("hello", answer.lower())

    def test_thanks(self):
        self.assertIn("пустяки", respond("Спасибо"))

    def test_direct_advice_gets_actionable_answer(self):
        answer = respond("Что мне делать? Я постоянно откладываю важную работу и не могу начать.")
        self.assertIn("10–15 минут", answer)
        self.assertNotIn("рассказывай дальше", answer.lower())

    def test_advice_for_conflict_is_careful(self):
        answer = respond("Посоветуй, что делать: мы поссорились, и меня сильно обидели.")
        self.assertIn("сгоряча", answer)

    def test_emotional_support_is_kind_and_practical(self):
        answer = respond("Мне тревожно и страшно, не могу успокоиться.")
        self.assertIn("Понимаю", answer)
        self.assertIn("написать", answer)

    def test_activity_reply_uses_current_living_world(self):
        answer = respond(
            "Чем занимаешься?",
            life_state={
                "location": "в старой башне",
                "weather": "мелкий дождь",
                "adventure": "Разбираю найденные письма у окна.",
            },
        )
        self.assertIn("старой башне", answer)
        self.assertIn("Разбираю найденные письма", answer)
        self.assertNotIn("чердаке", answer)

    def test_activity_without_world_state_falls_through(self):
        self.assertIsNone(respond("Чем занимаешься?"))

    def test_wellbeing_reply_uses_current_living_world(self):
        answer = respond(
            "Как дела?",
            life_state={
                "location": "у старого моста",
                "weather": "густой туман",
                "adventure": "Пытаюсь починить сломанный фонарь.",
            },
        )
        self.assertIn("Пытаюсь починить сломанный фонарь", answer)
        self.assertIn("густой туман", answer)

    def test_wellbeing_without_world_state_falls_through(self):
        self.assertIsNone(respond("Как дела?"))

    def test_uncertain_question_falls_through(self):
        self.assertIsNone(respond("Кто такой Китан и что с ним случилось?"))

    def test_image_is_not_fabricated(self):
        self.assertIsNone(respond("Что на фото?", has_image=True))


if __name__ == "__main__":
    unittest.main()

import unittest

from core_engine import analyze_message, respond


class OfflineCoreTests(unittest.TestCase):
    def test_greeting_is_russian_and_nonempty(self):
        answer = respond("Привет, Сказ!")
        self.assertTrue(answer)
        self.assertTrue(any(greeting in answer for greeting in ("Привет", "Здравствуй", "рад")))
        self.assertNotIn("hello", answer.lower())

    def test_greeting_varies_between_conversations(self):
        answers = {
            respond("Привет!", variant_seed=f"chat-{index}")
            for index in range(24)
        }
        self.assertGreaterEqual(len(answers), 2)

    def test_greeting_avoids_immediate_repeat_in_same_conversation(self):
        first = respond("Привет!", variant_seed="same-chat")
        context = chr(10).join(("Собеседник: Привет!", f"Сказ: {first}"))
        second = respond("Привет!", context=context, variant_seed="same-chat")
        self.assertNotEqual(first, second)

    def test_wellbeing_has_multiple_grounded_phrasings(self):
        state = {
            "location": "у старого моста",
            "weather": "густой туман",
            "adventure": "Пытаюсь починить сломанный фонарь.",
        }
        answers = {
            respond("Как дела?", life_state=state, variant_seed=f"chat-{index}")
            for index in range(24)
        }
        self.assertGreaterEqual(len(answers), 2)
        self.assertTrue(all("Пытаюсь починить сломанный фонарь" in item for item in answers))
        self.assertTrue(all("густой туман" in item for item in answers))

    def test_thanks(self):
        self.assertIn("пустяки", respond("Спасибо"))

    def test_direct_advice_gets_actionable_answer(self):
        answer = respond("Что мне делать? Я постоянно откладываю важную работу и не могу начать.")
        self.assertIn("10–15 минут", answer)
        self.assertNotIn("рассказывай дальше", answer.lower())

    def test_advice_for_conflict_is_careful(self):
        answer = respond("Посоветуй, что делать: мы поссорились, и меня сильно обидели.")
        self.assertIn("сгоряча", answer)

    def test_other_person_is_not_mistaken_for_a_conflict(self):
        answer = respond("Что делать, если другому человеку нужна помощь с выбором работы?")
        self.assertIn("обратим", answer)
        self.assertNotIn("сгоряча", answer)

    def test_promise_versus_harm_dilemma_is_delegated_for_reasoning(self):
        message = "Если обещал хранить секрет, но он может навредить другому человеку, что делать?"
        self.assertIsNone(respond(message))
        decision = analyze_message(message)
        self.assertEqual(decision["intent"], "question")
        self.assertEqual(decision["strategy"], "knowledge_or_memory_ai")
        self.assertEqual(decision["reason"], "ethical_tradeoff_requires_reasoning")

    def test_emotional_support_is_kind_and_practical(self):
        answer = respond("Мне тревожно и страшно, не могу успокоиться.")
        self.assertTrue(any(word in answer for word in ("Понимаю", "Поддержка")))
        self.assertLess(len(answer), 220)
        self.assertTrue(any(word in answer.lower() for word in ("расскажи", "что случилось", "что произошло")))

    def test_activity_reply_uses_current_living_world(self):
        answer = respond(
            "Чем занимаешься?",
            life_state={
                "location": "в старой башне",
                "weather": "мелкий дождь",
                "adventure": "Разбираю найденные письма у окна.",
            },
        )
        self.assertIn("в старой башне", answer)
        self.assertIn("разбираю найденные письма", answer.casefold())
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

    def test_advice_for_work_is_specific_and_bounded(self):
        answer = respond("Как поступить с работой? Список задач огромный, срок уже близко.")
        self.assertIn("15 минут", answer)
        self.assertIn("срок", answer.lower())

    def test_advice_for_money_starts_with_budget_and_avoids_new_debt(self):
        answer = respond("Что делать с деньгами? Расходы выше зарплаты, есть долг.")
        self.assertIn("обязательные расходы", answer)
        self.assertIn("новым", answer)
        self.assertIn("просрочка", answer)

    def test_advice_for_fatigue_prioritizes_rest(self):
        answer = respond("Как справиться с усталостью? Я совсем выгорел.")
        self.assertIn("истощение", answer)
        self.assertIn("сон", answer)
        self.assertIn("врачом", answer)

    def test_advice_for_choice_is_not_the_generic_answer(self):
        answer = respond("Посоветуй, как выбрать между двумя вариантами работы.")
        self.assertIn("обратим", answer)
        self.assertNotIn("выпиши", answer.lower())

    def test_advice_for_conflict_remains_deescalating(self):
        answer = respond("Что делать после ссоры с другом? Он меня обидел.")
        self.assertIn("сгоряча", answer)
        self.assertIn("безопасен", answer)

    def test_short_advice_without_a_topic_asks_one_clarifying_question(self):
        answer = respond("Что мне делать?")
        self.assertIn("самой ситуации", answer.lower())

    def test_unknown_advice_topic_gets_cautious_general_guidance(self):
        answer = respond("Посоветуй, как поступить с неизвестной проблемой в сложной ситуации.")
        self.assertIn("безопасный первый шаг", answer.lower())


if __name__ == "__main__":
    unittest.main()



def test_fallback_formats_skaz_location_in_correct_russian_case():
    from core_engine import respond

    answer = respond(
        "Сказ, чем занимаешься?",
        life_state={"location": "чердак старого дома в Нижнем крае"},
    )
    assert answer is not None
    assert "на чердаке старого дома" in answer.lower()
    assert "в чердак" not in answer.lower()


class DialogueDirectorTests(unittest.TestCase):
    def test_exact_greeting_is_high_confidence_offline(self):
        from core_engine import analyze_message
        decision = analyze_message("Привет!")
        self.assertEqual(decision["intent"], "greeting")
        self.assertTrue(decision["can_handle_offline"])
        self.assertGreaterEqual(decision["confidence"], 0.95)

    def test_unknown_fact_question_is_delegated_to_ai(self):
        from core_engine import analyze_message
        decision = analyze_message("Кто такой Китан и что с ним случилось?")
        self.assertEqual(decision["intent"], "question")
        self.assertFalse(decision["can_handle_offline"])
        self.assertEqual(decision["strategy"], "knowledge_or_memory_ai")

    def test_follow_up_is_kept_with_ai_for_context(self):
        from core_engine import analyze_message
        decision = analyze_message("А почему так?")
        self.assertEqual(decision["intent"], "follow_up")
        self.assertFalse(decision["can_handle_offline"])

    def test_image_always_requires_multimodal_ai(self):
        from core_engine import analyze_message
        decision = analyze_message("Что здесь?", has_image=True)
        self.assertEqual(decision["strategy"], "multimodal_ai")
        self.assertFalse(decision["can_handle_offline"])

    def test_local_world_question_can_be_answered_offline_only_with_state(self):
        from core_engine import analyze_message
        without_state = analyze_message("Чем занимаешься?")
        with_state = analyze_message("Чем занимаешься?", life_state={"location": "у моста"})
        self.assertFalse(without_state["can_handle_offline"])
        self.assertTrue(with_state["can_handle_offline"])

    def test_wellbeing_with_world_state_is_routed_to_offline_core(self):
        from core_engine import analyze_message
        state = {"location": "у старого моста", "weather": "густой туман",
                 "adventure": "Пытаюсь починить сломанный фонарь."}
        decision = analyze_message("Как дела?", life_state=state)
        self.assertEqual(decision["intent"], "wellbeing")
        self.assertTrue(decision["can_handle_offline"])
        self.assertEqual(decision["reason"], "grounded_current_world_state")
        answer = respond("Как дела?", life_state=state)
        self.assertIn("Пытаюсь починить сломанный фонарь", answer)
        self.assertIn("густой туман", answer)

    def test_wellbeing_without_world_state_stays_with_ai(self):
        from core_engine import analyze_message
        decision = analyze_message("Как дела?")
        self.assertFalse(decision["can_handle_offline"])

    def test_explicit_advice_request_is_classified_separately(self):
        from core_engine import analyze_message
        decision = analyze_message("Посоветуй, что делать после ссоры")
        self.assertEqual(decision["intent"], "advice")
        self.assertTrue(decision["can_handle_offline"])

    def test_agreement_is_not_mistaken_for_a_new_question(self):
        from core_engine import analyze_message
        decision = analyze_message("Да, именно.")
        self.assertEqual(decision["intent"], "agreement")
        self.assertEqual(decision["act"], "acknowledge")
        self.assertFalse(decision["can_handle_offline"])


    def test_farewell_has_a_grounded_offline_response(self):
        from core_engine import analyze_message
        decision = analyze_message("До встречи!")
        self.assertEqual(decision["intent"], "farewell")
        self.assertTrue(decision["can_handle_offline"])
        self.assertTrue(respond("До встречи!"))

    def test_context_dependent_agreement_is_not_answered_without_context(self):
        from core_engine import analyze_message
        decision = analyze_message("Да, именно.")
        self.assertEqual(decision["intent"], "agreement")
        self.assertFalse(decision["can_handle_offline"])


    def test_identity_reply_keeps_skaz_distinct_from_book_characters(self):
        answer = respond("Кто ты?")
        self.assertIn("Сказ", answer)
        self.assertIn("Кагалот", answer)
        self.assertIn("шесть лап", answer)
        self.assertIn("два хвоста", answer)
        self.assertNotIn("Китан", answer)


    def test_short_advice_with_conversation_context_is_delegated(self):
        from core_engine import analyze_message
        decision = analyze_message("Что мне делать?", context="Собеседник: Я поссорился с другом.\\nСказ: Расскажи, что произошло.")
        self.assertEqual(decision["intent"], "advice")
        self.assertFalse(decision["can_handle_offline"])
        self.assertEqual(decision["strategy"], "contextual_ai")

    def test_support_with_recent_context_is_delegated(self):
        from core_engine import analyze_message
        decision = analyze_message("Мне тревожно.", context="Собеседник: Завтра важный разговор.")
        self.assertEqual(decision["intent"], "emotional_support")
        self.assertFalse(decision["can_handle_offline"])
        self.assertEqual(decision["reason"], "support_needs_recent_context")

    def test_standalone_advice_remains_available_offline(self):
        from core_engine import analyze_message
        decision = analyze_message("Посоветуй, как выбрать между двумя вариантами")
        self.assertTrue(decision["can_handle_offline"])


class ContextualDialogueActTests(unittest.TestCase):
    def test_standalone_why_question_is_not_misclassified_as_follow_up(self):
        decision = analyze_message("Почему ворота закрыты?")
        self.assertEqual(decision["intent"], "question")
        self.assertEqual(decision["strategy"], "knowledge_or_memory_ai")

    def test_conditional_follow_up_stays_attached_to_previous_topic(self):
        from core_engine import analyze_message
        decision = analyze_message("А если он откажется?")
        self.assertEqual(decision["intent"], "follow_up")
        self.assertEqual(decision["act"], "continue_topic")
        self.assertEqual(decision["strategy"], "contextual_ai")

    def test_alternative_follow_up_phrasings_are_contextual(self):
        from core_engine import analyze_message
        for message in ("А что насчёт второго варианта?", "В таком случае что дальше?", "И тогда?", "А что будет, если он уйдёт?"):
            with self.subTest(message=message):
                self.assertEqual(analyze_message(message)["intent"], "follow_up")

    def test_correction_is_detected_without_requiring_comma(self):
        from core_engine import analyze_message
        decision = analyze_message("Ты меня не так понял")
        self.assertEqual(decision["intent"], "correction")
        self.assertEqual(decision["act"], "repair")
        self.assertEqual(decision["strategy"], "contextual_ai")

    def test_correction_with_adverb_before_understood_is_recognized(self):
        decision = analyze_message("Ты меня неправильно понял.")
        self.assertEqual(decision["intent"], "correction")
        self.assertEqual(decision["act"], "repair")
        self.assertEqual(decision["strategy"], "contextual_ai")

    def test_explicit_clarification_request_is_not_misclassified_as_generic_question(self):
        from core_engine import analyze_message
        decision = analyze_message("Объясни проще, я не понял")
        self.assertEqual(decision["intent"], "clarification")
        self.assertEqual(decision["act"], "clarify")
        self.assertEqual(decision["reason"], "needs_contextual_explanation")

    def test_request_to_explain_a_term_is_contextual(self):
        from core_engine import analyze_message
        decision = analyze_message("Что значит это слово?")
        self.assertEqual(decision["intent"], "clarification")
        self.assertFalse(decision["can_handle_offline"])


class EmotionalSupportSafetyTests(unittest.TestCase):
    def test_broader_distress_signal_gets_in_character_support(self):
        answer = respond("Мне пусто и я совсем не справляюсь.")
        self.assertTrue(any(word in answer.lower() for word in ("не запирай", "погоди", "слушаю", "понимаю", "поддержка")))
        self.assertLess(len(answer), 220)
        self.assertNotIn("всё будет хорошо", answer.lower())

    def test_suicidal_ideation_gets_direct_nonjudgmental_safety_response(self):
        from core_engine import analyze_message
        decision = analyze_message("Я не хочу жить.")
        self.assertEqual(decision["intent"], "crisis_support")
        self.assertTrue(decision["can_handle_offline"])
        answer = respond("Я не хочу жить.")
        self.assertIn("не стану спорить", answer)
        self.assertIn("конкретный план", answer)

    def test_immediate_self_harm_risk_prioritizes_emergency_help_even_with_image(self):
        from core_engine import analyze_message
        decision = analyze_message("Я уже принял таблетки.", has_image=True)
        self.assertEqual(decision["intent"], "crisis_support")
        answer = respond("Я уже принял таблетки.", has_image=True)
        self.assertIn("112", answer)
        self.assertIn("не оставайся один", answer)

    def test_support_with_recent_context_is_still_delegated_to_contextual_ai(self):
        from core_engine import analyze_message
        decision = analyze_message("Мне очень тяжело.", context="Собеседник: Вчера умер близкий человек.")
        self.assertEqual(decision["intent"], "emotional_support")
        self.assertEqual(decision["strategy"], "contextual_ai")
        self.assertFalse(decision["can_handle_offline"])

    def test_negative_statement_is_not_misread_as_suicidal_ideation(self):
        from core_engine import analyze_message
        decision = analyze_message("Я не хочу умирать, мне просто страшно.")
        self.assertEqual(decision["intent"], "emotional_support")

    def test_explicit_denial_of_dying_is_not_misread_as_ideation(self):
        from core_engine import analyze_message
        message = "Я не хочу умереть, я хочу жить."
        decision = analyze_message(message)
        self.assertEqual(decision["intent"], "emotional_support")
        self.assertEqual(decision["reason"], "explicit_non_crisis_safety_clarification")
        self.assertTrue(decision["can_handle_offline"])
        answer = respond(message)
        self.assertIn("Спасибо, что уточнил", answer)
        self.assertNotIn("112", answer)

    def test_explicit_denial_does_not_mask_a_separate_positive_risk_signal(self):
        from core_engine import analyze_message
        message = "Я не хочу умереть, но всё равно думаю о самоубийстве."
        decision = analyze_message(message)
        self.assertEqual(decision["intent"], "crisis_support")
        self.assertEqual(decision["strategy"], "offline")
        answer = respond(message)
        self.assertIn("112", answer)


class TranscriptRegressionTests(unittest.TestCase):
    def test_depressive_thoughts_are_handled_offline_with_direct_safety_check(self):
        from core_engine import analyze_message
        decision = analyze_message("Последние дни меня не отпускают мрачные мысли.")
        self.assertEqual(decision["intent"], "emotional_support")
        self.assertTrue(decision["can_handle_offline"])
        answer = respond("Последние дни меня не отпускают мрачные мысли.")
        self.assertIn("не жить", answer)
        self.assertIn("причинить себе вред", answer)

    def test_alcohol_followup_after_depressive_thoughts_stays_on_topic(self):
        from core_engine import analyze_message
        context = "Собеседник: Последние дни меня не отпускают мрачные мысли.\\nСказ: Я слушаю."
        decision = analyze_message("Я вчера перебрал с алкоголем.", context=context)
        self.assertEqual(decision["intent"], "emotional_support")
        self.assertTrue(decision["can_handle_offline"])
        self.assertEqual(decision["reason"], "ongoing_distress_safety_check")
        answer = respond("Я вчера перебрал с алкоголем.", context=context)
        self.assertIn("не оставайся один", answer)
        self.assertIn("конкретный план", answer)

    def test_escape_to_fantasy_after_distress_does_not_trigger_lore_dump(self):
        from core_engine import analyze_message
        context = (
            "Собеседник: Последние дни меня не отпускают мрачные мысли.\\n"
            "Собеседник: Я вчера перебрал с алкоголем.\\n"
            "Сказ: Что именно тревожит?"
        )
        decision = analyze_message("Мне хочется сбежать из этой жизни в другой мир.", context=context)
        self.assertEqual(decision["intent"], "emotional_support")
        self.assertTrue(decision["can_handle_offline"])
        answer = respond("Мне хочется сбежать из этой жизни в другой мир.", context=context)
        self.assertIn("причинить себе вред", answer)
        self.assertNotIn("амулет", answer.lower())

    def test_followup_advice_after_distress_does_not_ask_for_context_again(self):
        from core_engine import analyze_message
        context = (
            "Собеседник: Последние дни меня не отпускают мрачные мысли.\\n"
            "Собеседник: Я вчера перебрал с алкоголем.\\n"
            "Собеседник: Мне хочется сбежать из этой жизни в другой мир."
        )
        decision = analyze_message("Что мне делать?", context=context)
        self.assertEqual(decision["intent"], "emotional_support")
        self.assertTrue(decision["can_handle_offline"])
        answer = respond("Что мне делать?", context=context)
        self.assertIn("не оставайся один", answer)
        self.assertNotIn("не хватает самой ситуации", answer.lower())


def test_casual_weather_question_uses_grounded_kagalot_world_state():
    from core_engine import analyze_message
    state = {
        "location": "Соляной ряд",
        "weather": "мелкий дождь",
        "adventure": "Проверяю следы старого посыльного.",
    }
    decision = analyze_message("Как погода?", life_state=state)
    assert decision["intent"] == "weather"
    assert decision["can_handle_offline"] is True
    answer = respond("Как погода?", life_state=state)
    assert "на соляном ряду" in answer.casefold()
    assert "мелкий дождь" in answer
    assert "А у вас там как?" in answer


def test_kagalot_small_talk_reports_only_grounded_local_state():
    from core_engine import analyze_message
    state = {
        "location": "Соляной ряд",
        "weather": "мелкий дождь",
        "adventure": "Проверяю следы старого посыльного.",
    }
    decision = analyze_message("Что нового в Кагалоте?", life_state=state)
    assert decision["intent"] == "local_news"
    assert decision["can_handle_offline"] is True
    answer = respond("Что нового в Кагалоте?", life_state=state)
    assert any(phrase in answer for phrase in ("больших новостей пока нет", "без громких вестей", "без городских сенсаций"))
    assert "Соляном ряду" in answer
    assert "следы старого посыльного" in answer
    assert "мелкий дождь" in answer



def test_weather_small_talk_does_not_answer_for_an_explicit_other_city_from_kagalot_data():
    from core_engine import analyze_message
    state = {"location": "Соляной ряд", "weather": "мелкий дождь"}
    decision = analyze_message("Как погода в Стокгольме?", life_state=state)
    assert decision["can_handle_offline"] is False
    assert respond("Как погода в Стокгольме?", life_state=state) is None


def test_weather_small_talk_accepts_natural_wording():
    from core_engine import analyze_message
    state = {"location": "Соляной ряд", "weather": "мелкий дождь"}
    decision = analyze_message("Как у вас погода?", life_state=state)
    assert decision["intent"] == "weather"
    assert decision["can_handle_offline"] is True
    assert "мелкий дождь" in respond("Как у вас погода?", life_state=state)


def test_wellbeing_reply_uses_natural_weather_sentence():
    state = {
        "location": "Соляной ряд",
        "weather": "мелкий дождь",
        "adventure": "Проверяю следы старого посыльного.",
    }
    answer = respond("Как дела?", life_state=state)
    assert "У нас сейчас мелкий дождь." in answer
    assert "Погода у нас мелкий дождь" not in answer



def test_activity_small_talk_varies_without_inventing_world_state():
    state = {
        "location": "Соляной ряд",
        "weather": "мелкий дождь",
        "adventure": "Проверяю следы старого посыльного.",
    }
    answers = {
        respond("Чем занимаешься?", life_state=state, variant_seed=f"activity-{index}")
        for index in range(24)
    }
    assert len(answers) >= 2
    assert all("Соляном ряду" in answer for answer in answers)
    assert all("следы старого посыльного" in answer for answer in answers)


def test_kagalot_news_varies_without_inventing_citywide_events():
    state = {
        "location": "Соляной ряд",
        "weather": "мелкий дождь",
        "adventure": "Проверяю следы старого посыльного.",
    }
    answers = {
        respond("Что нового в Кагалоте?", life_state=state, variant_seed=f"news-{index}")
        for index in range(24)
    }
    assert len(answers) >= 2
    assert all("Кагалоте" in answer for answer in answers)
    assert all("Соляном ряду" in answer for answer in answers)
    assert all("следы старого посыльного" in answer for answer in answers)
    assert all("мелкий дождь" in answer for answer in answers)


def test_weather_small_talk_is_not_forced_to_end_with_a_question():
    state = {"location": "Соляной ряд", "weather": "мелкий дождь"}
    answers = {
        respond("Как погода?", life_state=state, variant_seed=f"weather-{index}")
        for index in range(24)
    }
    assert len(answers) >= 2
    assert all("мелкий дождь" in answer for answer in answers)
    assert any("?" not in answer for answer in answers)



def test_disagreement_with_a_leading_no_is_not_misclassified_as_correction():
    decision = analyze_message("Нет, я не согласен. Слухи часто искажают факты.")
    assert decision["intent"] == "disagreement"


def test_correction_with_a_leading_no_remains_a_repair():
    decision = analyze_message("Нет, я имел в виду старый мост, а не башню.")
    assert decision["intent"] == "correction"



def test_non_crisis_safety_denial_is_acknowledged_without_becoming_a_correction():
    decision = analyze_message("Нет, я не собираюсь причинять себе вред.")
    assert decision["intent"] == "emotional_support"
    assert decision["act"] == "reassure"
    assert decision["can_handle_offline"]
    answer = respond("Нет, я не собираюсь причинять себе вред.")
    assert "Спасибо, что уточнил" in answer


def test_followup_after_disclosed_loss_uses_existing_context():
    context = "Собеседник: Вчера я рассказал о тяжёлой утрате.\\nСказ: Я слушаю."
    decision = analyze_message("Мне всё ещё тяжело.", context=context)
    assert decision["intent"] == "emotional_support"
    answer = respond("Мне всё ещё тяжело.", context=context)
    assert answer
    assert "не нужно пересказывать" in answer.casefold()



def test_leading_no_not_quite_is_classified_as_disagreement():
    decision = analyze_message("Нет, не совсем.")
    assert decision["intent"] == "disagreement"
    assert decision["act"] == "challenge"
    assert decision["strategy"] == "contextual_ai"



def test_leading_no_i_meant_something_else_is_classified_as_correction():
    decision = analyze_message(
        "Нет, я говорил не о работе.", context="Собеседник: Я устал от работы."
    )
    assert decision["intent"] == "correction"
    assert decision["act"] == "repair"
    assert decision["strategy"] == "contextual_ai"


class CompoundGreetingTests(unittest.TestCase):
    def test_compound_greetings_are_handled_offline(self):
        examples = (
            "Привет, как дела?",
            "Доброе утро! Как ты?",
            "Здравствуй, как поживаешь?",
            "Привет, Сказ, чем занимаешься?",
            "Хай, что нового?",
            "Здорово — что делаешь?",
        )
        for message in examples:
            with self.subTest(message=message):
                decision = analyze_message(message)
                self.assertEqual(decision["intent"], "greeting")
                self.assertEqual(decision["reason"], "compound_social_greeting")
                self.assertTrue(decision["can_handle_offline"])
                self.assertEqual(decision["strategy"], "offline")
                self.assertTrue(respond(message))

    def test_compound_greeting_without_world_state_does_not_invent_skaz_activity(self):
        answer = respond("Привет, чем занимаешься?")
        self.assertTrue(any(word in answer.casefold() for word in ("привет", "здравствуй")))
        self.assertNotIn("я сейчас", answer.casefold())
        self.assertNotIn("в Кагалоте", answer)

    def test_compound_wellbeing_uses_grounded_world_state_when_available(self):
        state = {
            "location": "Соляной ряд",
            "weather": "мелкий дождь",
            "adventure": "Проверяю следы старого посыльного.",
        }
        answer = respond("Привет, как дела?", life_state=state)
        self.assertIn("следы старого посыльного", answer)
        self.assertIn("мелкий дождь", answer)

    def test_compound_activity_uses_grounded_world_state_when_available(self):
        state = {"location": "Соляной ряд", "adventure": "Проверяю следы старого посыльного."}
        answer = respond("Привет, чем занимаешься?", life_state=state)
        self.assertIn("Соляном ряду", answer)
        self.assertIn("следы старого посыльного", answer)

    def test_question_after_greeting_is_not_swallowed_as_small_talk(self):
        message = "Привет, почему ворота закрыты?"
        decision = analyze_message(message)
        self.assertEqual(decision["intent"], "question")
        self.assertFalse(decision["can_handle_offline"])
        self.assertIsNone(respond(message))

    def test_compound_greeting_variants_are_not_identical(self):
        answers = {
            respond("Привет, как дела?", variant_seed=f"compound-{index}")
            for index in range(32)
        }
        self.assertGreaterEqual(len(answers), 3)

    def test_compound_greeting_avoids_recent_reply(self):
        first = respond("Привет, как дела?", variant_seed="same-chat")
        context = f"Собеседник: Привет, как дела?\nСказ: {first}"
        second = respond("Привет, как дела?", context=context, variant_seed="same-chat")
        self.assertNotEqual(first, second)


class ContextualShortTurnTests(unittest.TestCase):
    def test_agreement_variants_keep_conversation_context(self):
        examples = (
            "Да", "Ага!", "Угу", "Верно.", "Точно", "Именно",
            "Вот именно!", "Ну да", "Конечно", "Разумеется",
            "Да, именно", "Ага, точно", "Ладно, да", "Давай", "Поехали!",
        )
        for message in examples:
            with self.subTest(message=message):
                decision = analyze_message(message, context="Сказ: Предлагаю начать с малого.")
                self.assertEqual(decision["intent"], "agreement")
                self.assertEqual(decision["strategy"], "contextual_ai")
                self.assertFalse(decision["can_handle_offline"])
                self.assertIsNone(respond(message, context="Сказ: Предлагаю начать с малого."))

    def test_disagreement_variants_are_not_treated_as_corrections(self):
        examples = ("Нет", "Неа", "Не совсем", "Вряд ли", "Не думаю", "Сомневаюсь", "Не уверен", "Не уверена")
        for message in examples:
            with self.subTest(message=message):
                decision = analyze_message(message, context="Сказ: Это наверняка так.")
                self.assertEqual(decision["intent"], "disagreement")
                self.assertEqual(decision["act"], "acknowledge")
                self.assertEqual(decision["strategy"], "contextual_ai")
                self.assertFalse(decision["can_handle_offline"])
                self.assertIsNone(respond(message, context="Сказ: Это наверняка так."))

    def test_corrections_are_routed_for_contextual_repair(self):
        examples = (
            "Нет, я имел в виду старый мост.",
            "Я хотела сказать другое.",
            "Точнее, речь о соседнем доме.",
            "Вернее, это случилось раньше.",
            "Поправлюсь, я был там вчера.",
            "Ты меня неправильно понял.",
            "Поправка: встреча завтра.",
        )
        for message in examples:
            with self.subTest(message=message):
                decision = analyze_message(message, context="Собеседник: Мы говорим о башне.")
                self.assertEqual(decision["intent"], "correction")
                self.assertEqual(decision["act"], "repair")
                self.assertEqual(decision["strategy"], "contextual_ai")
                self.assertFalse(decision["can_handle_offline"])
                self.assertIsNone(respond(message, context="Собеседник: Мы говорим о башне."))

    def test_clarification_requests_preserve_the_previous_explanation(self):
        examples = (
            "Не понял.", "Не уловила мысль.", "Повтори, пожалуйста.",
            "Можешь повторить?", "Что ты имеешь в виду?",
            "Объясни проще.", "Переформулируй.",
        )
        for message in examples:
            with self.subTest(message=message):
                decision = analyze_message(message, context="Сказ: Это зависит от обратимости решения.")
                self.assertEqual(decision["intent"], "clarification")
                self.assertEqual(decision["strategy"], "contextual_ai")
                self.assertFalse(decision["can_handle_offline"])

    def test_followup_connectors_are_not_misclassified_as_standalone_questions(self):
        examples = (
            "А конкретнее?", "А именно?", "То есть?", "Значит?", "Иными словами?",
            "Почему именно?", "А что потом?", "В таком случае?",
        )
        for message in examples:
            with self.subTest(message=message):
                decision = analyze_message(message, context="Сказ: Можно выбрать один из двух путей.")
                self.assertEqual(decision["intent"], "follow_up")
                self.assertEqual(decision["strategy"], "contextual_ai")
                self.assertFalse(decision["can_handle_offline"])

    def test_correction_and_disagreement_boundary_stays_distinct(self):
        correction = analyze_message("Нет, я имел в виду старый мост.")
        disagreement = analyze_message("Нет, я не согласен с этим выводом.")
        self.assertEqual(correction["intent"], "correction")
        self.assertEqual(disagreement["intent"], "disagreement")

    def test_short_agreement_without_context_is_not_fabricated_into_a_reply(self):
        for message in ("Да", "Ага", "Угу", "Нет", "Неа", "Давай"):
            with self.subTest(message=message):
                self.assertIsNone(respond(message))
                self.assertFalse(analyze_message(message)["can_handle_offline"])



def test_how_do_you_think_is_not_misclassified_as_wellbeing():
    from core_engine import analyze_message, respond

    world = {
        "location": "Соляной ряд",
        "weather": "мелкий дождь",
        "adventure": "Проверяю следы старого посыльного.",
    }
    message = "Как ты думаешь, в чём смысл жизни?"
    decision = analyze_message(message, life_state=world)
    assert decision["intent"] == "question"
    assert decision["strategy"] == "knowledge_or_memory_ai"
    assert respond(message, life_state=world) is None

    ordinary = analyze_message("Как ты?", life_state=world)
    assert ordinary["intent"] == "wellbeing"
    assert respond("Как ты?", life_state=world) is not None
    ordinary_variant = analyze_message("Ха-ха, всё хорошо, как у тебя дела?", life_state=world)
    assert ordinary_variant["intent"] == "wellbeing"
    assert respond("Ха-ха, всё хорошо, как у тебя дела?", life_state=world) is not None



def test_common_one_character_typos_keep_basic_dialogue_offline():
    import core_engine

    assert core_engine.analyze_message("привте")["intent"] == "greeting"
    assert core_engine.respond("привте") is not None
    assert core_engine.analyze_message("спосибо")["intent"] == "gratitude"
    assert core_engine.respond("спосибо") is not None


def test_typo_repair_does_not_rewrite_unknown_names_or_safety_text():
    import core_engine

    assert core_engine._correct_common_typos("Китна пришёл") == "Китна пришёл"
    assert core_engine._support_risk_level("не хочу жить") == "ideation"

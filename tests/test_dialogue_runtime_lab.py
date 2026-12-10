from tools.skaz_dialogue_lab import run_suite


def test_production_response_pipeline_dialogue_lab_passes():
    report = run_suite()
    assert report["mode"] == "synthetic_production_pipeline"
    assert report["real_telegram"] is False
    assert report["real_ai_provider"] is False
    assert report["total"] >= 5
    assert report["passed"] == report["total"], report["failed"]


def test_runtime_lab_exercises_offline_and_contextual_ai_routes():
    report = run_suite()
    by_id = {item["id"]: item for item in report["results"]}
    assert by_id["offline_greeting_and_repeat"]["ai_calls"] == 0
    assert by_id["offline_crisis_safety"]["ai_calls"] == 0
    assert by_id["canon_question_and_contextual_followup"]["ai_calls"] == 2
    assert by_id["provider_failure_fallback"]["passed"]


def test_runtime_lab_passes_real_skaz_persona_and_voice_to_ai_requests():
    import asyncio
    from tools.skaz_dialogue_lab import DialogueHarness

    with DialogueHarness(["Ответ по тестовому канону."]) as harness:
        asyncio.run(harness.turn("Кто построил башню у Чёрного тракта?"))
        assert harness.prompts, "the canon question should use the contextual AI route"
        system = harness.prompts[0]["system"]
        assert "ЛИЧНОСТЬ И ЛИЧНАЯ ЛЕТОПИСЬ СКАЗА" in system
        assert "РУКОВОДСТВО ПО ЖИВОЙ РЕЧИ И ПОСТРОЕНИЮ ФРАЗ" in system
        assert "не обычным сетевым помощником" in system
        assert "любопытный, наблюдательный, ехидный" in system

def test_runtime_lab_checks_no_ai_routing_per_turn_after_ai_calls():
    report = run_suite()
    scenario = next(
        item for item in report["results"]
        if item["id"] == "ai_turn_then_offline_no_ai_followups"
    )
    assert scenario["passed"], scenario["failures"]
    assert scenario["ai_calls"] == 1
    assert scenario["turns"] == 3



def test_runtime_lab_covers_philosophy_science_art_ethics_and_humor():
    report = run_suite()
    by_id = {item["id"]: item for item in report["results"]}
    expected = {
        "philosophy_meaning_of_life",
        "philosophy_free_will",
        "ethics_truth_and_mercy",
        "science_uncertainty",
        "art_why_people_create",
        "history_lessons",
        "language_and_words",
        "thoughtful_disagreement",
        "absurd_imagination",
        "consciousness_and_evidence",
        "multi_turn_identity_and_change",
    }
    assert expected <= by_id.keys()
    for scenario_id in expected:
        assert by_id[scenario_id]["passed"], (scenario_id, by_id[scenario_id]["failures"])
    assert by_id["multi_turn_identity_and_change"]["turns"] == 2
    assert by_id["multi_turn_identity_and_change"]["ai_calls"] == 2


def test_reflective_scenarios_receive_the_new_voice_guidance():
    import asyncio
    from tools.skaz_dialogue_lab import DialogueHarness

    with DialogueHarness([
        "Не думаю, что у жизни есть одна готовая цель.",
    ]) as harness:
        asyncio.run(harness.turn("Как ты думаешь, в чём смысл жизни?"))
        assert harness.prompts
        system = harness.prompts[0]["system"].casefold()
        assert "разговоры о философии, науке и незнакомых темах" in system
        assert "собственную позицию" in system



def test_runtime_lab_covers_personal_character_and_cross_domain_dialogues():
    report = run_suite()
    by_id = {item["id"]: item for item in report["results"]}
    expected = {
        "character_old_maps",
        "character_broken_mechanisms",
        "character_evidence_over_rumor",
        "character_not_a_mascot",
        "character_flaws",
        "character_wants_to_travel",
        "curiosity_about_user_world",
        "trust_after_mistake",
        "promise_weight",
        "curiosity_risk",
        "courage_and_fear",
        "memory_reliability",
        "technology_neutrality",
        "science_gravity",
        "astronomy_observable_universe",
        "music_and_emotion",
        "useless_collections",
        "trade_and_sharing",
        "logic_liar_paradox",
        "nine_lives",
        "door_memory",
        "multi_turn_correcting_map",
        "multi_turn_topic_return",
    }
    assert expected <= by_id.keys()
    for scenario_id in expected:
        assert by_id[scenario_id]["passed"], (scenario_id, by_id[scenario_id]["failures"])
    assert by_id["multi_turn_correcting_map"]["ai_calls"] == 2
    assert by_id["multi_turn_topic_return"]["turns"] == 3
    assert by_id["multi_turn_topic_return"]["ai_calls"] == 3



def test_runtime_lab_covers_100_cross_domain_scenarios_and_consciousness_boundaries():
    report = run_suite()
    by_id = {item["id"]: item for item in report["results"]}
    expected = {
        "science_echo",
        "electricity_flow",
        "ai_consciousness",
        "satellites_orbit",
        "robot_responsibility",
        "history_source",
        "monuments_and_memory",
        "folklore_and_myth",
        "stories_and_empathy",
        "painting_and_beauty",
        "poetry_and_words",
        "justice_and_equality",
        "lying_and_protection",
        "sincere_apology",
        "boundaries_without_cruelty",
        "learning_from_mistakes",
        "repair_or_replace",
        "recipes_and_culture",
        "work_and_rest",
        "time_feels_faster",
        "multi_turn_ai_consciousness",
        "multi_turn_history_source",
        "multi_turn_boundaries",
        "multi_turn_learning",
        "multi_turn_art_science_return",
    }
    assert len(by_id) == 100
    assert expected <= by_id.keys()
    for scenario_id in expected:
        assert by_id[scenario_id]["passed"], (scenario_id, by_id[scenario_id]["failures"])
    assert by_id["multi_turn_ai_consciousness"]["ai_calls"] == 3
    assert by_id["multi_turn_history_source"]["turns"] == 3
    assert by_id["multi_turn_learning"]["ai_calls"] == 3
    assert sum(item["turns"] for item in report["results"]) == 139


def test_runtime_lab_covers_new_unfamiliar_domains_and_long_reasoning_chains():
    report = run_suite()
    by_id = {item["id"]: item for item in report["results"]}
    expected = {"philosophy_unfair_law","philosophy_luck_and_effort","science_probability","science_entropy","science_evolution","astronomy_light_travel","mathematics_infinity","ecology_small_actions","economics_shortage","architecture_old_houses","language_translation","history_archaeology","history_monuments","ethics_loyalty","ethics_punishment","art_restoration","music_silence","memory_false_memory","technology_automation","science_model_limits","multi_turn_belief_revision","multi_turn_disagreement_then_repair","multi_turn_science_to_history","multi_turn_ethics_tradeoff","multi_turn_art_then_physics"}
    assert len(expected) == 25
    assert expected <= by_id.keys()
    for scenario_id in expected:
        assert by_id[scenario_id]["passed"], (scenario_id, by_id[scenario_id]["failures"])
    assert by_id["multi_turn_belief_revision"]["turns"] == 3
    assert by_id["multi_turn_disagreement_then_repair"]["ai_calls"] == 2
    assert by_id["multi_turn_ethics_tradeoff"]["turns"] == 3


def test_production_response_pipeline_uses_private_continuity_after_sqlite_reopen(tmp_path, monkeypatch):
    import asyncio

    import bot
    import storage
    from conversation_memory import empty_continuity, format_continuity
    from tools.skaz_dialogue_lab import DialogueHarness

    database = tmp_path / "pipeline_continuity_restart.db"
    monkeypatch.setattr(storage, "DB", database)
    storage.init_db()

    user_id = 910000001  # DialogueHarness synthetic private user.
    other_user_id = 910000002
    stamp = "2026-12-10T03:30:00+00:00"
    storage.ensure_memory_default(user_id, user_id, True, stamp)
    storage.ensure_memory_default(other_user_id, other_user_id, True, stamp)

    storage.save_message(
        user_id, user_id, "Тестовый собеседник",
        "Я обещал проверить старую карту после работы", 9001, stamp,
    )
    storage.save_message(
        other_user_id, other_user_id, "Другой собеседник",
        "Чужая тайна: не раскрывать содержание письма", 9002, stamp,
    )

    continuity = empty_continuity()
    continuity["commitments"] = [{
        "text": "Проверить старую карту после работы",
        "status": "open",
        "source_kind": "direct_user",
        "evidence_ids": ["db:9001"],
    }]
    storage.save_person_profile(
        user_id, "Тестовый собеседник", "Синтетический личный профиль",
        stamp, continuity=continuity,
    )

    other_continuity = empty_continuity()
    other_continuity["important_context"] = [{
        "text": "Чужая тайна: содержание личного письма",
        "status": "confirmed",
        "source_kind": "direct_user",
        "evidence_ids": ["db:9002"],
    }]
    storage.save_person_profile(
        other_user_id, "Другой собеседник", "Другой синтетический профиль",
        stamp, continuity=other_continuity,
    )

    # Re-open the durable database as startup would before a new chat session.
    with storage.connect() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    storage.init_db()

    with DialogueHarness(["Ты обещал проверить старую карту после работы."]) as harness:
        monkeypatch.setattr(bot, "get_person_profile", storage.get_person_profile)
        monkeypatch.setattr(bot, "get_person_continuity", storage.get_person_continuity)
        monkeypatch.setattr(bot, "format_continuity", format_continuity)

        answer = asyncio.run(
            harness.turn("Вернёмся к старой карте: что я обещал проверить после работы?")
        )

        assert harness.prompts, "personal-memory follow-up should use contextual AI"
        prompt = harness.prompts[-1]["prompt"]
        assert "Проверить старую карту после работы" in prompt
        assert "Чужая тайна" not in prompt
        assert "проверить старую карту после работы" in answer.casefold()

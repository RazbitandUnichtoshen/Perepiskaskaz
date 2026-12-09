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

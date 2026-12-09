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

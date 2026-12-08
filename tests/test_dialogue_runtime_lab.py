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

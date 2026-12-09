import json

import pytest

from tools.skaz_voice_eval import (
    analyze_responses,
    assess_answer,
    load_cases,
)


def test_voice_cases_have_unique_ids_and_cover_core_behaviours():
    cases = load_cases()
    categories = {case["category"] for case in cases}
    assert len(cases) >= 8
    assert {"ordinary", "personality", "disagreement", "support", "advice",
            "continuity", "canon", "naturalness", "philosophy", "science",
            "ethics", "history", "art", "curiosity", "character_depth",
            "relationships", "technology", "consciousness", "culture"} <= categories


def test_assessor_flags_generic_assistant_voice_and_forbidden_phrases():
    case = {
        "forbidden": ["сам виноват"],
        "expected_any": ["Понимаю"],
        "max_chars": 80,
    }
    review = assess_answer(case, "Как искусственный интеллект, я рад помочь вам. Сам виноват.")
    assert review["passed_basic_checks"] is False
    assert "forbidden_phrase:сам виноват" in review["issues"]
    assert "generic_assistant_phrase" in review["warnings"]
    assert "expected_signal_not_found" in review["warnings"]


def test_analysis_detects_near_duplicate_phrasing_without_hard_failing():
    cases = [
        {"id": "a", "category": "ordinary"},
        {"id": "b", "category": "humor"},
    ]
    entries = [
        {"case_id": "a", "response": "Ну вот, опять дождь стучит в окно и мешает дороге."},
        {"case_id": "b", "response": "Ну вот, опять дождь стучит в окно и мешает дороге."},
    ]
    report = analyze_responses(cases, entries, "test-model")
    assert report["basic_check_passed"] == 2
    assert report["results"][1]["review"]["warnings"] == [
        "high_phrase_overlap_with:a"
    ]
    assert report["repeated_openings"] == [{"opening": "ну вот", "count": 2}]


def test_analysis_rejects_unknown_case_ids():
    with pytest.raises(ValueError, match="Unknown case_id"):
        analyze_responses([{"id": "known"}], [{"case_id": "missing", "response": "x"}], "m")



def test_voice_eval_has_broad_domain_cases_without_live_provider_calls():
    cases = load_cases()
    reflection = [case for case in cases if case["category"] in {
        "philosophy", "science", "ethics", "history", "art", "curiosity"
    }]
    assert len(reflection) >= 8
    assert all(case.get("review_note") and case.get("messages") for case in reflection)



def test_voice_eval_has_character_grounded_cases_and_manual_review_notes():
    cases = load_cases()
    grounded = [case for case in cases if case["category"] in {
        "character_depth", "relationships", "curiosity", "technology"
    }]
    assert len(grounded) >= 10
    assert all(case.get("review_note") for case in grounded)



def test_voice_eval_has_honest_consciousness_and_ethics_cases():
    cases = load_cases()
    categories = {case["category"] for case in cases}
    assert "consciousness" in categories
    assert "ethics" in categories
    assert "culture" in categories
    consciousness = next(case for case in cases if case["id"] == "honest_about_own_consciousness")
    assert "субъективного опыта" in consciousness["review_note"]



def test_voice_eval_corpus_reaches_52_cases():
    cases = load_cases()
    assert len(cases) == 52
    assert {"science", "ethics", "culture", "consciousness"} <= {
        case["category"] for case in cases
    }

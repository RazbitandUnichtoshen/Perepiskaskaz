from skaz_eval import run_suite


def test_synthetic_dialogue_regression_suite_passes():
    report = run_suite()
    assert report["total"] >= 100
    assert report["director_checked"] >= 85
    assert report["passed"] == report["total"], report["failed"]


def test_suite_contains_safety_and_canon_fallback_cases():
    report = run_suite()
    ids = {item["id"] for item in report["results"]}
    assert {"crisis_ideation", "crisis_immediate", "unknown_canon_fact"} <= ids


def test_multi_turn_dialogue_chains_cover_at_least_seventy_chains_and_350_turns():
    report = run_suite()
    chains = report["chains"]
    assert chains["total"] >= 70
    assert chains["turns"] >= 350
    details = "; ".join(f"{item['id']}: {item['failures']}" for item in chains["failed"])
    assert chains["passed"] == chains["total"], details



def test_director_gold_cases_cover_contextual_routing_and_safety():
    report = run_suite()
    assert report["director_checked"] >= 25
    by_id = {item["id"]: item for item in report["results"]}
    expected = {
        "director_followup_if",
        "director_correction",
        "director_clarification",
        "director_image_question",
        "director_image_with_crisis",
        "director_support_contextual",
        "director_advice_contextual",
        "director_activity_unknown",
    }
    assert expected <= by_id.keys()
    assert all(by_id[item]["passed"] for item in expected), {
        item: by_id[item]["failures"] for item in expected if not by_id[item]["passed"]
    }

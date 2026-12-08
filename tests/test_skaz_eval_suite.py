from skaz_eval import run_suite


def test_synthetic_dialogue_regression_suite_passes():
    report = run_suite()
    assert report["total"] >= 10
    assert report["passed"] == report["total"], report["failed"]


def test_suite_contains_safety_and_canon_fallback_cases():
    report = run_suite()
    ids = {item["id"] for item in report["results"]}
    assert {"crisis_ideation", "crisis_immediate", "unknown_canon_fact"} <= ids


def test_multi_turn_dialogue_chains_cover_at_least_fifty_chains_and_250_turns():
    report = run_suite()
    chains = report["chains"]
    assert chains["total"] >= 50
    assert chains["turns"] >= 250
    details = "; ".join(f"{item['id']}: {item['failures']}" for item in chains["failed"])
    assert chains["passed"] == chains["total"], details

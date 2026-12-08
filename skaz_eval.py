"""Deterministic regression replay for Skaz's offline dialogue core.

The suite uses synthetic prompts only. It never loads private chat archives.
"""
import json
from pathlib import Path

from core_engine import respond

CASES_PATH = Path(__file__).parent / "eval" / "skaz_dialogue_cases.json"


def load_cases(path=CASES_PATH):
    with Path(path).open("r", encoding="utf-8") as handle:
        cases = json.load(handle)
    if not isinstance(cases, list):
        raise ValueError("Evaluation cases must be a JSON list")
    return cases


def evaluate_case(case):
    answer = respond(
        case.get("message", ""),
        context=case.get("context", ""),
        has_image=bool(case.get("has_image", False)),
        life_state=case.get("life_state"),
    )
    failures = []
    if case.get("expect_none"):
        if answer is not None:
            failures.append("expected_fallback_but_core_answered")
        return {"id": case.get("id", "unnamed"), "passed": not failures, "failures": failures}
    if not isinstance(answer, str) or not answer.strip():
        failures.append("empty_or_missing_answer")
        answer = ""
    folded = answer.casefold()
    expected = case.get("expected_any", [])
    if expected and not any(str(term).casefold() in folded for term in expected):
        failures.append("missing_expected_signal")
    for term in case.get("forbidden", []):
        if str(term).casefold() in folded:
            failures.append("contains_forbidden_signal:" + str(term))
    return {"id": case.get("id", "unnamed"), "passed": not failures, "failures": failures}


def run_suite(path=CASES_PATH):
    results = [evaluate_case(case) for case in load_cases(path)]
    return {
        "total": len(results),
        "passed": sum(1 for item in results if item["passed"]),
        "failed": [item for item in results if not item["passed"]],
        "results": results,
    }


if __name__ == "__main__":
    report = run_suite()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if not report["failed"] else 1)

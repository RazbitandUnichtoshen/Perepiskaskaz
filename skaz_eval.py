"""Deterministic regression replay for Skaz's offline dialogue core.

The suite uses synthetic prompts only. It never loads private chat archives.
"""
import json
from pathlib import Path

from core_engine import analyze_message, respond

CASES_PATH = Path(__file__).parent / "eval" / "skaz_dialogue_cases.json"
CHAINS_PATH = Path(__file__).parent / "eval" / "skaz_dialogue_chains.json"


def load_cases(path=CASES_PATH):
    with Path(path).open("r", encoding="utf-8") as handle:
        cases = json.load(handle)
    if not isinstance(cases, list):
        raise ValueError("Evaluation cases must be a JSON list")
    return cases


def evaluate_case(case):
    failures = []
    answer = None
    if not case.get("director_only"):
        answer = respond(
            case.get("message", ""),
            context=case.get("context", ""),
            has_image=bool(case.get("has_image", False)),
            life_state=case.get("life_state"),
        )
        if case.get("expect_none"):
            if answer is not None:
                failures.append("expected_fallback_but_core_answered")
        else:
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

    director_expected = case.get("director_expected")
    if director_expected:
        decision = analyze_message(
            case.get("message", ""),
            context=case.get("context", ""),
            has_image=bool(case.get("has_image", False)),
            life_state=case.get("life_state"),
        )
        for key, expected_value in director_expected.items():
            actual_value = decision.get(key)
            if actual_value != expected_value:
                failures.append(
                    "director_mismatch:" + key + ":expected=" + repr(expected_value)
                    + ":actual=" + repr(actual_value)
                )

    return {
        "id": case.get("id", "unnamed"),
        "passed": not failures,
        "failures": failures,
        "director_checked": bool(director_expected),
    }

def load_chains(path=CHAINS_PATH):
    with Path(path).open("r", encoding="utf-8") as handle:
        chains = json.load(handle)
    if not isinstance(chains, list):
        raise ValueError("Evaluation chains must be a JSON list")
    return chains


def evaluate_chain(chain):
    history = []
    failures = []
    for index, step in enumerate(chain.get("steps", []), start=1):
        context = "\n".join(history[-18:])
        answer = respond(
            step.get("message", ""),
            context=context,
            has_image=bool(step.get("has_image", False)),
            life_state=step.get("life_state"),
        )
        if step.get("expect_none"):
            if answer is not None:
                failures.append({"step": index, "reason": "expected_fallback_but_core_answered"})
        else:
            if not isinstance(answer, str) or not answer.strip():
                failures.append({"step": index, "reason": "empty_or_missing_answer"})
                answer = ""
            folded = answer.casefold()
            expected = step.get("expected_any", [])
            if expected and not any(str(term).casefold() in folded for term in expected):
                failures.append({"step": index, "reason": "missing_expected_signal"})
            for term in step.get("forbidden", []):
                if str(term).casefold() in folded:
                    failures.append({"step": index, "reason": "contains_forbidden_signal:" + str(term)})
        history.append("Собеседник: " + str(step.get("message", ""))[:700])
        if isinstance(answer, str) and answer.strip():
            history.append("Сказ: " + answer[:700])
    return {"id": chain.get("id", "unnamed"), "steps": len(chain.get("steps", [])),
            "passed": not failures, "failures": failures}


def run_suite(path=CASES_PATH, chains_path=CHAINS_PATH):
    results = [evaluate_case(case) for case in load_cases(path)]
    chain_results = [evaluate_chain(chain) for chain in load_chains(chains_path)]
    return {
        "total": len(results),
        "passed": sum(1 for item in results if item["passed"]),
        "failed": [item for item in results if not item["passed"]],
        "results": results,
        "director_checked": sum(1 for item in results if item.get("director_checked")),
        "chains": {
            "total": len(chain_results),
            "turns": sum(item["steps"] for item in chain_results),
            "passed": sum(1 for item in chain_results if item["passed"]),
            "failed": [item for item in chain_results if not item["passed"]],
            "results": chain_results,
        },
    }


if __name__ == "__main__":
    report = run_suite()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if not report["failed"] and not report["chains"]["failed"] else 1)

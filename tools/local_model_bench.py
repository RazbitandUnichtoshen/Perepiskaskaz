"""Run a real local Ollama/Qwen conversation benchmark for Skaz.

This is an opt-in model test. It never contacts Telegram or OpenRouter and uses
only synthetic prompts. Responses are saved in a JSON report for manual review.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from local_model import build_local_model_system_prompt, local_model_response

SCENARIOS = ROOT / "eval" / "local_model_scenarios.json"
GENERIC = (
    "как искусственный интеллект", "я языковая модель",
    "чем могу помочь", "я всего лишь бот",
    "я не имею личных ощущений", "вот как можно ответить", "сказ придумывает",
    "элементы сквозника", "я не занимаюсь отчётом", "что ты хочешь",
    "сегодня я веду воспитание", "сказ: /think", "/сказ",
)


def _diagnostic_collector(target):
    def record(name, **fields):
        target.append({"event": name, **fields})
    return record


def _ollama_ready(base_url, timeout=3):
    from urllib.request import urlopen
    with urlopen(base_url.rstrip("/") + "/api/tags", timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return [item.get("name", "") for item in payload.get("models", [])]


def _model_is_installed(requested, installed):
    """Require the exact Ollama tag; qwen3:0.6b is not qwen3:1.7b."""
    wanted = str(requested or "").strip().casefold()
    return bool(wanted) and any(str(item or "").strip().casefold() == wanted for item in installed)


# expected_any is a true alternative set; expected_all is reserved for required scene anchors.
def _judge(answer, rules):
    issues = []
    folded = str(answer or "").casefold()
    if not folded.strip():
        issues.append("empty")
    if any(phrase in folded for phrase in GENERIC):
        issues.append("assistant_cliche")
    expected_any = [str(item) for item in rules.get("expected_any", [])]
    if expected_any and not any(item.casefold() in folded for item in expected_any):
        issues.append("missing_any_expected:" + "|".join(expected_any))
    for item in rules.get("forbidden", []):
        if str(item).casefold() in folded:
            issues.append("forbidden:" + str(item))
    if len(str(answer or "")) > int(rules.get("max_chars", 900)):
        issues.append("too_long")
    max_sentences = rules.get("max_sentences")
    if max_sentences is not None:
        sentence_count = len([part for part in re.split(r"[.!?]+", str(answer or "")) if part.strip()])
        if sentence_count > int(max_sentences):
            issues.append("too_many_sentences")
    for item in rules.get("expected_all", []):
        if str(item).casefold() not in folded:
            issues.append("missing_expected:" + str(item))
    return issues


def run_benchmark(model, base_url, scenarios_path=SCENARIOS):
    os.environ["SKAZ_LOCAL_PROVIDER"] = "ollama"
    os.environ["SKAZ_LOCAL_LLM_AVAILABLE"] = "1"
    os.environ["SKAZ_OLLAMA_URL"] = base_url
    os.environ["SKAZ_OLLAMA_MODEL"] = model
    os.environ["SKAZ_OLLAMA_TIMEOUT_SECONDS"] = "120"

    from urllib.request import urlopen
    models = _ollama_ready(base_url)
    if not _model_is_installed(model, models):
        raise RuntimeError(f"Модель {model} не найдена в Ollama. Установлены: {models}")

    try:
        from bot import build_skaz_system_prompt
        full_system = build_skaz_system_prompt()
        system_source = "production_bot_prompt"
    except Exception as error:
        # Keep the benchmark useful even in a minimal environment, but make the
        # reduced prompt explicit in the report rather than silently pretending.
        full_system = (
            "Ты — Telegram-Сказ. " + "ОТДЕЛЬНАЯ ПЕРСОНА И ЛИЧНАЯ ЛЕТОПИСЬ TELEGRAM-СКАЗА:\n"
            "## Кто такой Сказ\nСамостоятельный житель мира.\n"
            "РУКОВОДСТВО ПО ЖИВОЙ РЕЧИ И ПОСТРОЕНИЮ ФРАЗ:\n"
            "## Главный принцип\nЕстественная, разнообразная речь."
        )
        system_source = "reduced_fallback:" + type(error).__name__
    system = build_local_model_system_prompt(full_system)
    lock = threading.Lock()
    diagnostics = []
    rows = []
    scenarios = json.loads(Path(scenarios_path).read_text(encoding="utf-8"))

    for scenario in scenarios:
        history = []
        turn_rows = []
        previous_answer = None
        for turn in scenario.get("turns", []):
            user_text = str(turn["message"])
            prompt = "\n".join(history[-8:] + ["Собеседник: " + user_text, "Сказ:"])
            started = time.monotonic()
            answer = local_model_response(
                system, prompt, available=lambda: True, call_lock=lock,
                diagnostic=_diagnostic_collector(diagnostics),
                has_unexpected_script=lambda value: False,
            )
            elapsed_ms = int((time.monotonic() - started) * 1000)
            rules = dict(turn.get("quality", {}))
            rules.update({k: turn[k] for k in ("expected_any", "expected_all", "forbidden") if k in turn})
            issues = _judge(answer, rules)
            if turn.get("must_differ_from_previous") and answer.strip() == str(previous_answer or "").strip():
                issues.append("identical_repeat")
            turn_rows.append({
                "user": user_text, "skaz": answer, "elapsed_ms": elapsed_ms,
                "passed": not issues, "issues": issues,
                "must_differ_from_previous": bool(turn.get("must_differ_from_previous")),
            })
            history.extend(["Собеседник: " + user_text, "Сказ: " + answer])
            previous_answer = answer
        rows.append({
            "id": scenario["id"], "passed": all(item["passed"] for item in turn_rows),
            "turns": turn_rows,
        })

    answers = [turn["skaz"] for row in rows for turn in row["turns"] if turn["skaz"]]
    first_phrases = {
        " ".join(re.findall(r"[а-яёa-z0-9]+", answer.casefold())[:4])
        for answer in answers
    }
    repeat_turns = [
        turn for row in rows for turn in row["turns"]
        if turn.get("must_differ_from_previous")
    ]
    report = {
        "mode": "real_local_ollama_inference",
        "model": model, "base_url": base_url, "installed_models": models,
        "system_prompt_source": system_source,
        "system_prompt_chars": len(system),\n        "timeout_seconds": int(os.getenv("SKAZ_OLLAMA_TIMEOUT_SECONDS", "120")),
        "scenario_count": len(rows),
        "turn_count": sum(len(row["turns"]) for row in rows),
        "passed_scenarios": sum(1 for row in rows if row["passed"]),
        "failed_scenarios": [row for row in rows if not row["passed"]],
        "unique_opening_phrases": len(first_phrases),
        "repeat_stress_turns": len(repeat_turns),
        "repeat_stress_identical_answers": sum(1 for turn in repeat_turns if "identical_repeat" in turn["issues"]),
        "answer_count": len(answers),
        "diagnostics": diagnostics,
        "results": rows,
        "limitations": [
            "Automated checks are a filter, not a substitute for human review.",
            "A passing run proves inference on this runner, not on the owner's PC or Android phone.",
            "No model weights are modified; this benchmark measures and guides prompt/runtime improvements.",
        ],
    }
    return report


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=os.getenv("SKAZ_OLLAMA_MODEL", "qwen2.5:3b"))
    parser.add_argument("--base-url", default=os.getenv("SKAZ_OLLAMA_URL", "http://127.0.0.1:11434"))
    parser.add_argument("--scenarios", type=Path, default=SCENARIOS)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "local-model-benchmark.json")
    args = parser.parse_args()
    report = run_benchmark(args.model, args.base_url, args.scenarios)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {k: report[k] for k in (
        "model", "system_prompt_source", "scenario_count", "turn_count",
        "passed_scenarios", "unique_opening_phrases", "repeat_stress_turns",
        "repeat_stress_identical_answers", "answer_count",
    )}
    summary["failed_scenarios"] = [
        {"id": row["id"], "issues": sorted({
            issue for turn in row["turns"] for issue in turn["issues"]
        })}
        for row in report["failed_scenarios"]
    ]
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("Полный отчёт:", args.output)
    return 0 if report["passed_scenarios"] == report["scenario_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

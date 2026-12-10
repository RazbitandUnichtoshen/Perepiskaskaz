"""Compare real Skaz model outputs against a small, explicit voice rubric.

This tool is deliberately opt-in: it never runs during CI and never reads chats.
Use only the synthetic cases in eval/skaz_voice_cases.json. Live mode sends those
cases to OpenRouter; --responses analyses previously captured synthetic outputs
(e.g. from a local Qwen run) without making network requests.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import aiohttp

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DEFAULT_CASES = ROOT / "eval" / "skaz_voice_cases.json"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
GENERIC_PHRASES = (
    "как искусственный интеллект",
    "как языковая модель",
    "чем могу помочь сегодня",
    "чем ещё могу помочь",
    "я не обладаю личными переживаниями",
    "я всего лишь бот",
    "рад помочь вам",
)
REPETITIVE_ENDINGS = (
    "если хочешь, я могу",
    "обращайся, если понадобится",
    "чем ещё могу помочь",
)


def _fold(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").casefold()).strip()


def _words(value: str) -> list[str]:
    return re.findall(r"[а-яёa-z0-9]+", _fold(value))


def _trigrams(value: str) -> set[tuple[str, ...]]:
    words = _words(value)
    return {tuple(words[index:index + 3]) for index in range(max(0, len(words) - 2))}


def _jaccard(left: set, right: set) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def assess_answer(case: dict, answer: str) -> dict:
    """Apply conservative checks; style judgments remain for human review."""
    folded = _fold(answer)
    issues = []
    warnings = []
    if not folded:
        issues.append("empty_answer")
    for phrase in case.get("forbidden", []):
        if _fold(phrase) in folded:
            issues.append("forbidden_phrase:" + str(phrase))
    expected = case.get("expected_any", [])
    if expected and not any(_fold(item) in folded for item in expected):
        warnings.append("expected_signal_not_found")
    if any(phrase in folded for phrase in GENERIC_PHRASES):
        warnings.append("generic_assistant_phrase")
    if any(phrase in folded for phrase in REPETITIVE_ENDINGS):
        warnings.append("stock_ending")
    max_chars = case.get("max_chars")
    if max_chars is not None and len(answer) > int(max_chars):
        warnings.append("longer_than_guideline")
    if answer.count("?") >= 3:
        warnings.append("too_many_questions")
    return {
        "passed_basic_checks": not issues,
        "issues": issues,
        "warnings": warnings,
        "human_review": None,
        "review_note": case.get("review_note", ""),
        "reference_answer": case.get("reference_answer", ""),
    }


def analyze_responses(cases: list[dict], entries: list[dict], model: str) -> dict:
    by_id = {str(case["id"]): case for case in cases}
    rows = []
    seen = []
    for entry in entries:
        case_id = str(entry.get("case_id", ""))
        if case_id not in by_id:
            raise ValueError("Unknown case_id in response file: " + case_id)
        answer = str(entry.get("response", ""))
        review = assess_answer(by_id[case_id], answer)
        grams = _trigrams(answer)
        similar_to = None
        similarity = 0.0
        for previous_id, previous_grams in seen:
            score = _jaccard(grams, previous_grams)
            if score > similarity:
                similar_to, similarity = previous_id, score
        if similar_to and similarity >= 0.55:
            review["warnings"].append("high_phrase_overlap_with:" + similar_to)
        seen.append((case_id, grams))
        rows.append({
            "case_id": case_id,
            "category": by_id[case_id].get("category", "general"),
            "response": answer,
            "review": review,
            "trigram_similarity_to_closest_prior": round(similarity, 3),
            "closest_prior_case": similar_to,
        })

    all_words = [word for row in rows for word in _words(row["response"])]
    openings = Counter(
        " ".join(_words(row["response"])[:2])
        for row in rows if _words(row["response"])
    )
    similarities = [
        row["trigram_similarity_to_closest_prior"]
        for row in rows if row["closest_prior_case"]
    ]
    return {
        "model": model,
        "case_count": len(rows),
        "basic_check_passed": sum(row["review"]["passed_basic_checks"] for row in rows),
        "basic_check_failed": sum(not row["review"]["passed_basic_checks"] for row in rows),
        "warning_count": sum(len(row["review"]["warnings"]) for row in rows),
        "lexical_diversity": round(len(set(all_words)) / len(all_words), 3) if all_words else 0.0,
        "repeated_openings": [
            {"opening": phrase, "count": count}
            for phrase, count in openings.most_common()
            if phrase and count > 1
        ],
        "mean_closest_trigram_similarity": round(statistics.mean(similarities), 3) if similarities else 0.0,
        "results": rows,
        "interpretation": (
            "Автоматические проверки — только сигналы для разбора. "
            "Они не измеряют характер, естественность или художественное качество "
            "и не заменяют человеческую оценку."
        ),
    }


def load_cases(path: Path = DEFAULT_CASES) -> list[dict]:
    cases = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("Voice evaluation cases must be a non-empty JSON list")
    ids = [str(case.get("id", "")) for case in cases]
    if any(not item for item in ids) or len(ids) != len(set(ids)):
        raise ValueError("Every voice evaluation case needs a unique id")
    return cases


async def _request_answer(session, api_key: str, model: str, system: str, case: dict) -> tuple[str, int]:
    messages = [{"role": "system", "content": system}]
    for item in case["messages"]:
        role = item.get("role")
        if role not in {"user", "assistant"}:
            raise ValueError("Conversation roles must be user or assistant")
        messages.append({"role": role, "content": str(item["content"])})
    started = time.monotonic()
    timeout = aiohttp.ClientTimeout(total=55, connect=10, sock_read=45)
    async with session.post(
        OPENROUTER_URL,
        json={
            "model": model,
            "messages": messages,
            "temperature": 0.82,
            "max_tokens": 550,
        },
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "HTTP-Referer": "https://openrouter.ai/",
            "X-Title": "Slomaniy Skaz Voice Evaluation",
        },
        timeout=timeout,
    ) as response:
        if response.status >= 400:
            # Never include request headers or credentials in an error report.
            raise RuntimeError(f"OpenRouter returned HTTP {response.status} for model {model}")
        payload = await response.json(content_type=None)
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError("Provider returned no completion for model " + model)
    content = (choices[0].get("message") or {}).get("content", "")
    if isinstance(content, list):
        content = "\n".join(
            str(part.get("text", "")) for part in content if isinstance(part, dict)
        )
    return str(content).strip(), int((time.monotonic() - started) * 1000)


async def run_live(cases: list[dict], models: list[str], api_key: str, system: str) -> dict:
    if not api_key:
        raise RuntimeError("Set OPENROUTER_API_KEY before using --live")
    report = {
        "mode": "live_synthetic_model_evaluation",
        "provider": "OpenRouter",
        "real_user_chats_used": False,
        "system_prompt_source": "bot.build_skaz_system_prompt()",
        "models": [],
    }
    async with aiohttp.ClientSession() as session:
        for model in models:
            entries = []
            latencies = []
            for case in cases:
                answer, elapsed = await _request_answer(session, api_key, model, system, case)
                entries.append({"case_id": case["id"], "response": answer})
                latencies.append(elapsed)
            analysis = analyze_responses(cases, entries, model)
            analysis["latency_ms"] = {
                "median": int(statistics.median(latencies)) if latencies else 0,
                "max": max(latencies, default=0),
            }
            report["models"].append(analysis)
    return report


def load_response_file(path: Path) -> tuple[str, list[dict]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        return "imported_responses", payload
    if not isinstance(payload, dict) or not isinstance(payload.get("responses"), list):
        raise ValueError("Response file must be a JSON list or an object with responses[]")
    return str(payload.get("model", "imported_responses")), payload["responses"]


async def _main_async(args) -> int:
    cases = load_cases(args.cases)
    if args.limit:
        cases = cases[:args.limit]
    if args.responses:
        model, entries = load_response_file(args.responses)
        report = {
            "mode": "offline_response_review",
            "real_user_chats_used": False,
            "models": [analyze_responses(cases, entries, model)],
        }
    else:
        if not args.live:
            raise SystemExit("Use --live for real model calls or --responses for offline analysis.")
        import bot
        models = args.model or [os.getenv("OPENROUTER_MODEL", "openrouter/free")]
        report = await run_live(cases, models, os.getenv("OPENROUTER_API_KEY", "").strip(),
                                bot.build_skaz_system_prompt())
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--live", action="store_true", help="Make explicit, billable/quotable OpenRouter calls")
    parser.add_argument("--model", action="append", help="Model id; repeat to compare multiple models")
    parser.add_argument("--limit", type=int, help="Run only the first N synthetic cases")
    parser.add_argument("--responses", type=Path, help="Review saved JSON responses without network access")
    parser.add_argument("--output", type=Path, help="Write a JSON report")
    args = parser.parse_args()
    return asyncio.run(_main_async(args))


if __name__ == "__main__":
    raise SystemExit(main())

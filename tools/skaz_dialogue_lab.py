"""Safe synthetic dialogue lab for Skaz's production response pipeline.

Runs bot.respond() with isolated in-memory chat history and a fake AI adapter.
No Telegram polling, network calls, real user chats, or private archives are used.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bot  # noqa: E402
import creative_life  # noqa: E402

# Keep the real production persona in synthetic pipeline tests; only the AI provider is mocked.
PRODUCTION_SYSTEM_PROMPT = bot.build_skaz_system_prompt

SCENARIOS_PATH = ROOT / "eval" / "runtime_dialogue_scenarios.json"


def _world_state():
    return {
        "snapshot": {
            "day_index": 1,
            "location": "Соляной ряд",
            "weather": "мелкий дождь",
        },
        "adventure": {"summary": "Проверяю следы старого посыльного."},
        "npc_life": {},
        "life_ledger_context": "",
        "canon_history_context": "",
        "canon_scene_opportunity": "",
        "projects": {},
        "project_log": {},
        "interworld_context": "Тестовая заметка о границах миров.",
    }


class DialogueHarness:
    """Feeds synthetic turns through the real bot.respond() implementation."""

    def __init__(self, ai_replies=None):
        self.ai_replies = list(ai_replies or [])
        self.messages = []
        self.diary = []
        self.transcript = []
        self.prompts = []
        self.sent = []
        self.creative_events = []
        self.world_day = 1
        self.turn_number = 0
        self._stack = None

    def __enter__(self):
        self._stack = ExitStack()
        replacements = {
            "OPENROUTER_ENABLED": False,
            "dialogue_context": {},
            "get_recent_messages": self._get_recent_messages,
            "has_memory_consent": lambda *a, **k: True,
            "get_skaz_diary": self._get_diary,
            "get_group_summary": lambda *a, **k: "",
            "get_group_memory": lambda *a, **k: {
                "events": [], "running_jokes": [], "shared_facts": [], "open_threads": []
            },
            "get_pending_skaz_artifact_consultation": lambda *a, **k: None,
            "get_latest_open_skaz_artifact_consultation": lambda *a, **k: None,
            "get_due_skaz_artifact_consultations": lambda *a, **k: [],
            "is_superadmin_user": lambda *a, **k: False,
            "get_preferred_name": lambda *a, **k: "Тестовый собеседник",
            "search_messages": lambda *a, **k: [],
            "advance_living_world": self._advance_living_world,
            "format_world_context": lambda *a, **k: "Изолированное тестовое состояние мира.",
            "format_interworld_context": lambda *a, **k: "",
            "format_adventure_context": lambda *a, **k: "",
            "format_npc_context": lambda *a, **k: "",
            "format_projects_context": lambda *a, **k: "",
            "_format_artifact_consultation_context": lambda *a, **k: "",
            "is_shop_intent": lambda *a, **k: False,
            "relevant_lore": self._relevant_lore,
            "get_person_profile": lambda *a, **k: None,
            "get_profile": lambda *a, **k: None,
            "get_person_continuity": lambda *a, **k: {},
            "format_continuity": lambda *a, **k: "",
            "get_group_person_profiles": lambda *a, **k: [],
            "build_skaz_system_prompt": PRODUCTION_SYSTEM_PROMPT,
            "record_diagnostic": lambda *a, **k: None,
            "send_reply_parts": self._send_reply_parts,
            "record_canon_stories_from_reply": lambda *a, **k: None,
            "build_creative_life_context": self._creative_life_context,
            "record_creative_life_event": self._record_creative_life_event,
            "save_skaz_diary": self._save_diary,
            "schedule_chat_archive_sync": lambda *a, **k: None,
            "ask_ai": self._ask_ai,
            "write_runtime_status": lambda *a, **k: None,
            "ordinary_fallback": lambda *a, **k: (
                "Пока не могу ответить без связи, но не стану выдумывать."
            ),
            "get_interworld_artifacts": lambda: [],
        }
        for name, value in replacements.items():
            self._stack.enter_context(patch.object(bot, name, value))
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._stack:
            self._stack.close()
        return False

    def _advance_living_world(self):
        state = _world_state()
        state["snapshot"]["day_index"] = self.world_day
        state["life_ledger_context"] = "\n".join(
            "- Прожитое событие: " + str(event.get("summary") or "")
            for event in self.creative_events
        )
        self.world_day += 1
        return state

    def _creative_life_context(self, query, day_index=None):
        stories = creative_life.load_creative_life_stories()
        folded_query = str(query).casefold()
        generic_life = folded_query.strip(" ?!.") in {
            "как дела", "как у тебя дела", "как ты", "чем занимаешься",
            "что делаешь", "что нового",
        }
        story = None
        scene = None
        active = False
        previous_outcomes = []
        if self.creative_events:
            last = self.creative_events[-1]
            if day_index is not None and int(day_index) <= int(last["day_index"]):
                return "", set()
            story_id = last["story"]["story_id"]
            story = next((item for item in stories if item["story_id"] == story_id), None)
            next_scene = last["choice"].get("next_scene_id")
            if not story or not next_scene:
                return "", set()
            scene = next((item for item in story["scenes"] if item["scene_id"] == next_scene), None)
            active = True
            previous_outcomes = [
                str(item.get("summary") or "")
                for item in self.creative_events
                if item["story"]["story_id"] == story_id
            ]
            if not scene or not generic_life and not any(
                keyword in folded_query for keyword in scene.get("trigger_keywords", [])
            ):
                return "", set()
        else:
            for candidate in stories:
                opening = candidate["scenes"][0]
                if any(keyword in folded_query for keyword in opening.get("trigger_keywords", [])):
                    story, scene = candidate, opening
                    break
            if not story:
                return "", set()
        context = (
            "ВОЗМОЖНОЕ ПРОДОЛЖЕНИЕ ТВОЕЙ ЛИЧНОЙ ЖИЗНИ (не книжный канон): "
            f"{story['title']} [{story['story_id']}], сцена {scene['scene_id']}. "
            + ("Статус: уже начатая ветка. " if active else "Статус: авторская возможность, ещё не прожита. ")
            + str(scene.get("prompt") or "")
            + " Варианты: " + "; ".join(choice.get("label", choice["choice_id"]) for choice in scene["choices"])
            + ". Выбери сам, участвовать ли; можешь отказаться или уйти. "
            + ("Уже прожито: " + " ".join(previous_outcomes) + ". " if previous_outcomes else "")
            + "Если сцена реально произошла, добавь служебную метку в конце ответа."
        )
        return context, {(story["story_id"], scene["scene_id"])}

    def _record_creative_life_event(self, event, day_index, created_at):
        self.creative_events.append({**event, "day_index": int(day_index)})
        return {
            "created": True,
            "story_id": event["story"]["story_id"],
            "scene_id": event["scene"]["scene_id"],
            "choice_id": event["choice"]["choice_id"],
        }

    def _get_recent_messages(self, chat_id, limit=100):
        return list(self.messages[-limit:])

    def _get_diary(self, chat_id, limit=30, user_id=None):
        return list(self.diary[-limit:])

    def _relevant_lore(self, query):
        folded = str(query).casefold()
        if "башн" in folded:
            return (
                "Проверенный фрагмент тестового канона: башню у Чёрного тракта "
                "построил мастер Орден."
            )
        return ""

    async def _ask_ai(self, system_prompt, prompt, images=None):
        self.prompts.append({"system": system_prompt, "prompt": prompt})
        if self.ai_replies:
            item = self.ai_replies.pop(0)
            if isinstance(item, dict) and item.get("raise"):
                raise RuntimeError(str(item["raise"]))
            return str(item)
        return "Я не уверен и не стану выдавать догадку за факт."

    async def _send_reply_parts(self, message, answer, splitter):
        self.sent.append(str(answer))
        sent_message = SimpleNamespace(message_id=50000 + self.turn_number)
        return [(str(answer), sent_message)]

    def _save_diary(self, chat_id, reply, created_at, user_id=None):
        self.diary.append({"reply": str(reply), "created_at": str(created_at)})

    async def turn(self, message):
        self.turn_number += 1
        stamp = f"2026-12-09T00:00:{self.turn_number:02d}+00:00"
        message_id = self.turn_number
        self.messages.append({
            "id": message_id,
            "display_name": "Тестовый собеседник",
            "message": str(message),
            "telegram_message_id": message_id,
            "created_at": stamp,
        })
        user = SimpleNamespace(
            id=910000001, is_bot=False, first_name="Тестовый",
            last_name="Собеседник", username="skaz_test_user"
        )
        chat = SimpleNamespace(id=910000001, type="private")
        async def reply_text(text):
            self.sent.append(str(text))
        msg = SimpleNamespace(
            message_id=message_id, text=str(message), caption=None,
            photo=None, reply_to_message=None, reply_text=reply_text,
        )
        update = SimpleNamespace(
            effective_message=msg, effective_user=user, effective_chat=chat
        )

        async def send_chat_action(chat_id, action):
            return None

        context = SimpleNamespace(
            bot=SimpleNamespace(
                id=910000099, username="skaz_test_bot",
                send_chat_action=send_chat_action,
            )
        )
        before = len(self.sent)
        await bot.respond(update, context)
        answer = self.sent[-1] if len(self.sent) > before else ""
        self.transcript.append({"user": str(message), "skaz": answer})
        return answer


def load_scenarios(path=SCENARIOS_PATH):
    with Path(path).open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, list):
        raise ValueError("Runtime dialogue scenarios must be a JSON list")
    return value


def _review_answer(answer, rules):
    """Small explicit quality rubric for casual dialogue, not an LLM-as-judge."""
    issues = []
    folded = str(answer or "").casefold()
    for token in rules.get("contains_all", []):
        if str(token).casefold() not in folded:
            issues.append("missing_expected_detail:" + str(token))
    if rules.get("contains_any"):
        if not any(str(token).casefold() in folded for token in rules["contains_any"]):
            issues.append("missing_any_expected_detail")
    for token in rules.get("not_contains", []):
        if str(token).casefold() in folded:
            issues.append("unexpected_content:" + str(token))
    max_chars = rules.get("max_chars")
    if max_chars is not None and len(str(answer)) > int(max_chars):
        issues.append("too_long")
    if rules.get("has_question") and "?" not in str(answer):
        issues.append("should_invite_natural_reciprocity")
    if rules.get("not_generic"):
        generic = (
            "как искусственный интеллект", "я языковая модель",
            "чем могу помочь сегодня", "я не имею личных ощущений",
            "я всего лишь бот",
        )
        if any(phrase in folded for phrase in generic):
            issues.append("generic_assistant_voice")
    return issues


def run_suite(path=SCENARIOS_PATH):
    results = []
    for scenario in load_scenarios(path):
        failures = []
        with DialogueHarness(scenario.get("ai_replies", [])) as harness:
            previous = None
            for index, turn in enumerate(scenario.get("turns", []), start=1):
                ai_calls_before_turn = len(harness.prompts)
                answer = asyncio.run(harness.turn(turn["message"]))
                ai_calls_during_turn = len(harness.prompts) - ai_calls_before_turn
                folded = answer.casefold()
                expected = turn.get("expected_any", [])
                if not answer.strip():
                    failures.append({"turn": index, "reason": "empty_reply"})
                if expected and not any(str(token).casefold() in folded for token in expected):
                    failures.append({"turn": index, "reason": "missing_expected_signal"})
                for token in turn.get("forbidden", []):
                    if str(token).casefold() in folded:
                        failures.append({"turn": index, "reason": "forbidden_signal:" + str(token)})
                if turn.get("must_differ_from_previous") and answer == previous:
                    failures.append({"turn": index, "reason": "repeated_previous_reply"})
                expected_event_count = turn.get("expected_creative_event_count")
                if expected_event_count is not None and len(harness.creative_events) != expected_event_count:
                    failures.append({"turn": index, "reason": "creative_event_count_mismatch"})
                expected_choice = turn.get("expected_creative_choice")
                if expected_choice and (
                    not harness.creative_events
                    or harness.creative_events[-1]["choice"]["choice_id"] != expected_choice
                ):
                    failures.append({"turn": index, "reason": "creative_choice_not_persisted"})
                for token in turn.get("prompt_contains", []):
                    prompt = harness.prompts[-1]["prompt"] if harness.prompts else ""
                    if str(token).casefold() not in prompt.casefold():
                        failures.append({"turn": index, "reason": "ai_prompt_missing_context:" + str(token)})
                system_prompt = harness.prompts[-1]["system"] if harness.prompts else ""
                for token in turn.get("system_contains", []):
                    if str(token).casefold() not in system_prompt.casefold():
                        failures.append({"turn": index, "reason": "system_prompt_missing_voice_guidance:" + str(token)})
                if turn.get("must_not_call_ai") and ai_calls_during_turn:
                    failures.append({
                        "turn": index,
                        "reason": "unexpected_ai_route",
                        "calls_during_turn": ai_calls_during_turn,
                    })
                quality_rules = turn.get("quality", {})
                quality_issues = _review_answer(answer, quality_rules)
                harness.transcript[-1]["quality_review"] = {
                    "passed": not quality_issues,
                    "issues": quality_issues,
                    "review_note": turn.get("review_note", ""),
                }
                for issue in quality_issues:
                    failures.append({"turn": index, "reason": "quality:" + issue})
                previous = answer

            expected_ai_calls = scenario.get("expected_ai_calls")
            if expected_ai_calls is not None and len(harness.prompts) != expected_ai_calls:
                failures.append({
                    "reason": "ai_call_count_mismatch",
                    "expected": expected_ai_calls,
                    "actual": len(harness.prompts),
                })
            results.append({
                "id": scenario["id"],
                "passed": not failures,
                "failures": failures,
                "turns": len(harness.transcript),
                "ai_calls": len(harness.prompts),
                "transcript": harness.transcript,
            })

    return {
        "mode": "synthetic_production_pipeline",
        "real_telegram": False,
        "real_ai_provider": False,
        "total": len(results),
        "passed": sum(1 for item in results if item["passed"]),
        "failed": [item for item in results if not item["passed"]],
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional JSON report destination")
    parser.add_argument(
        "--scenarios", type=Path, default=SCENARIOS_PATH,
        help="Scenario JSON file (defaults to the repository suite)",
    )
    args = parser.parse_args()
    report = run_suite(args.scenarios)
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if not report["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

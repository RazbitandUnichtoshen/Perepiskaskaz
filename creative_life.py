"""Runtime bridge between creative workshop stories and Skaz's lived biography.

Markdown remains the authors' source. Only validated choices emitted for a scene
actually offered to the dialogue model are persisted as lived events.
"""
import json
import re

from creative_context import refresh_creative_docs
from storage import (
    get_skaz_creative_story_states,
    get_skaz_creative_story_events,
    record_skaz_creative_story_event,
)

_STORY_BLOCK = re.compile(
    r"<!--\s*SKAZ_LIFE_STORY\s*(\{.*?\})\s*SKAZ_LIFE_STORY\s*-->",
    re.DOTALL,
)
_EVENT_MARKER = re.compile(r"\[\[SKAZ_LIFE_EVENT\s+(\{.*?\})\s*\]\]", re.DOTALL)
_GENERIC_LIFE_QUESTIONS = (
    "как дела", "как у тебя дела", "как ты", "чем занимаешься", "что делаешь",
    "что нового", "как поживаешь", "как прошёл день", "как прошел день",
)


def load_creative_life_stories(docs=None):
    """Read structured story blocks from all current Markdown files in creative/."""
    source = refresh_creative_docs() if docs is None else docs
    stories = []
    for filename, body in source:
        for match in _STORY_BLOCK.finditer(str(body)):
            try:
                story = json.loads(match.group(1))
            except (TypeError, ValueError):
                continue
            if not isinstance(story, dict) or story.get("schema_version") != 1:
                continue
            story_id = str(story.get("story_id") or "").strip()
            scenes = story.get("scenes")
            if not story_id or not isinstance(scenes, list):
                continue
            valid_scenes = []
            seen = set()
            for scene in scenes:
                if not isinstance(scene, dict):
                    continue
                scene_id = str(scene.get("scene_id") or "").strip()
                choices = scene.get("choices")
                if not scene_id or scene_id in seen or not isinstance(choices, list):
                    continue
                valid_choices = []
                seen_choices = set()
                for choice in choices:
                    if not isinstance(choice, dict):
                        continue
                    choice_id = str(choice.get("choice_id") or "").strip()
                    if not choice_id or choice_id in seen_choices or not str(choice.get("outcome") or "").strip():
                        continue
                    clean_choice = dict(choice)
                    effect = choice.get("relationship_effect")
                    if effect is not None:
                        effect = effect if isinstance(effect, dict) else {}
                        try:
                            trust_delta = int(effect.get("trust_delta", 0) or 0)
                        except (TypeError, ValueError):
                            trust_delta = 0
                        safe_effect = {"trust_delta": max(-5, min(5, trust_delta))}
                        bond = str(effect.get("bond") or "").strip()
                        if bond in {
                            "знакомые", "постепенно сближаются", "приятели",
                            "друзья", "держат дистанцию", "напряжённые отношения", "в ссоре",
                        }:
                            safe_effect["bond"] = bond
                        clean_choice["relationship_effect"] = safe_effect
                    clean_choice["choice_id"] = choice_id
                    valid_choices.append(clean_choice)
                    seen_choices.add(choice_id)
                if not valid_choices:
                    continue
                clean = dict(scene)
                clean["scene_id"] = scene_id
                clean["choices"] = valid_choices
                keywords = scene.get("trigger_keywords", [])
                clean["trigger_keywords"] = [
                    str(word).casefold() for word in keywords
                    if isinstance(word, str) and word.strip()
                ] if isinstance(keywords, list) else []
                valid_scenes.append(clean)
                seen.add(scene_id)
            if valid_scenes:
                scene_ids = {item["scene_id"] for item in valid_scenes}
                for scene in valid_scenes:
                    scene["choices"] = [
                        choice for choice in scene["choices"]
                        if not choice.get("next_scene_id")
                        or str(choice["next_scene_id"]) in scene_ids
                    ]
                valid_scenes = [scene for scene in valid_scenes if scene["choices"]]
            if valid_scenes:
                clean_story = dict(story)
                clean_story.update(story_id=story_id, scenes=valid_scenes, source=filename)
                stories.append(clean_story)
    # Duplicate IDs in different files are ambiguous; ignore all copies.
    counts = {}
    for story in stories:
        counts[story["story_id"]] = counts.get(story["story_id"], 0) + 1
    return [story for story in stories if counts[story["story_id"]] == 1]


def _matches(query, scene, allow_generic=False):
    folded = str(query or "").casefold()
    if allow_generic and any(term in folded for term in _GENERIC_LIFE_QUESTIONS):
        return True
    return any(keyword and keyword in folded for keyword in scene.get("trigger_keywords", []))


def build_creative_life_context(query, day_index=None, docs=None, allow_new=False):
    """Offer one relevant next scene without claiming that it has happened."""
    stories = load_creative_life_stories(docs)
    states = {item["story_id"]: item for item in get_skaz_creative_story_states()}
    candidates = []
    for story in stories:
        state = states.get(story["story_id"], {})
        if state.get("status") == "completed":
            continue
        if (state.get("status") == "active" and day_index is not None
                and state.get("last_day") is not None
                and int(day_index) <= int(state["last_day"])):
            continue
        scenes = story["scenes"]
        wanted = state.get("next_scene_id") if state.get("status") == "active" else None
        # An unstarted story may only enter at its opening scene; never jump to a later chapter by keyword.
        ordered = ([scene for scene in scenes if scene["scene_id"] == wanted]
                   if wanted else scenes[:1])
        if wanted and not ordered:
            continue
        for scene in ordered:
            if _matches(query, scene, allow_generic=bool(wanted) or bool(allow_new)):
                candidates.append((story, scene, bool(wanted)))
                break
    if not candidates:
        return "", set()
    # Prefer an active thread; rotate new opportunities across world days.
    candidates.sort(key=lambda item: (not item[2], item[0]["story_id"]))
    active_candidates = [item for item in candidates if item[2]]
    if active_candidates:
        story, scene, active = active_candidates[0]
    elif allow_new and day_index is not None and candidates:
        story, scene, active = candidates[int(day_index) % len(candidates)]
    else:
        story, scene, active = candidates[0]
    lines = [
        "ВОЗМОЖНОЕ ПРОДОЛЖЕНИЕ ТВОЕЙ ЛИЧНОЙ ЖИЗНИ (не книжный канон):",
        f"История: {story.get('title', story['story_id'])} [{story['story_id']}]",
        f"Источник: {story['source']}; сцена: {scene['scene_id']}.",
        "Статус: уже начатая ветка." if active else "Статус: авторская возможность, ещё не прожита.",
        str(scene.get("prompt") or "").strip(),
        "Возможные направления — не меню и не обязательные варианты:",
    ]
    for choice in scene["choices"]:
        lines.append(f"- {choice.get('label', choice['choice_id'])}")
    lines.append(
        "Оставайся самостоятельным: можешь выбрать один из вариантов, отказаться, "
        "промолчать, уйти или поступить иначе. Не форсируй сцену, если разговору "
        "она не подходит. Не называй событие состоявшимся, пока действительно не "
        "разыграл его в этом ответе. Если ты совершил конкретный выбор и описал его "
        "как произошедший, добавь в самом конце ответа служебную метку "
        "[[SKAZ_LIFE_EVENT {\"story_id\":\"...\",\"scene_id\":\"...\","
        "\"choice_id\":\"...\"}]]. Метка не показывается собеседнику. "
        "Не добавляй метку за одно упоминание истории, гипотетический ответ или "
        "обсуждение вариантов."
    )
    return "\n".join(lines), {(story["story_id"], scene["scene_id"])}


def extract_creative_life_event(answer, offered_scene_ids=None):
    """Remove internal markers and accept one choice only for the exact offered scene."""
    text = str(answer or "")
    offered = {
        (str(item[0]), str(item[1]))
        for item in (offered_scene_ids or ())
        if isinstance(item, (tuple, list)) and len(item) == 2
    }
    matches = list(_EVENT_MARKER.finditer(text))
    if not matches:
        # Never leak malformed/internal marker fragments to Telegram.
        cleaned = re.sub(r"\[\[SKAZ_LIFE_EVENT.*?$", "", text, flags=re.DOTALL).rstrip()
        return cleaned, None
    cleaned = _EVENT_MARKER.sub("", text).rstrip()
    # Multiple claims in one response are ambiguous; strip them all and persist none.
    if len(matches) != 1:
        return cleaned, None
    try:
        payload = json.loads(matches[0].group(1))
    except (TypeError, ValueError):
        return cleaned, None
    if not isinstance(payload, dict):
        return cleaned, None
    story_id = str(payload.get("story_id") or "")
    scene_id = str(payload.get("scene_id") or "")
    choice_id = str(payload.get("choice_id") or "")
    if (story_id, scene_id) not in offered:
        return cleaned, None
    for story in load_creative_life_stories():
        if story["story_id"] != story_id:
            continue
        scene = next((item for item in story["scenes"] if item["scene_id"] == scene_id), None)
        if not scene:
            return cleaned, None
        choice = next((item for item in scene["choices"] if item["choice_id"] == choice_id), None)
        if not choice:
            return cleaned, None
        return cleaned, {
            "story": story, "scene": scene, "choice": choice,
            "summary": str(choice["outcome"]),
        }
    return cleaned, None


def _safe_relationship_effect(effect):
    effect = effect if isinstance(effect, dict) else {}
    try:
        trust_delta = int(effect.get("trust_delta", 0) or 0)
    except (TypeError, ValueError):
        trust_delta = 0
    safe = {"trust_delta": max(-5, min(5, trust_delta))}
    bond = str(effect.get("bond") or "").strip()
    if bond in {
        "знакомые", "постепенно сближаются", "приятели",
        "друзья", "держат дистанцию", "напряжённые отношения", "в ссоре",
    }:
        safe["bond"] = bond
    return safe


def record_creative_life_event(event, day_index, created_at):
    """Atomically persist one validated story choice, its chronicle and NPC effects."""
    if not isinstance(event, dict):
        return None
    story = event["story"]
    scene = event["scene"]
    choice = event["choice"]
    known = {
        str(item.get("id") or ""): item
        for item in story.get("participants", [])
        if isinstance(item, dict) and item.get("id")
    }
    raw_participants = choice.get("participants")
    if raw_participants is None:
        raw_participants = scene.get("participants")
    if raw_participants is None:
        raw_participants = list(known.values())
    effects = choice.get("relationship_effects")
    effects = effects if isinstance(effects, dict) else {}
    default_effect = choice.get("relationship_effect")
    participants = []
    for item in raw_participants:
        participant = known.get(str(item)) if isinstance(item, str) else item
        if not isinstance(participant, dict):
            continue
        npc_id = str(participant.get("id") or "").strip()
        npc_name = str(participant.get("name") or "").strip()
        if not npc_id or not npc_name:
            continue
        effect = effects.get(npc_id, default_effect if default_effect is not None else {"trust_delta": 0})
        participants.append({
            "id": npc_id,
            "name": npc_name,
            "location": str(story.get("location") or "место из творческой истории"),
            "relationship_effect": _safe_relationship_effect(effect),
        })
    return record_skaz_creative_story_event(
        story["story_id"], scene["scene_id"], choice["choice_id"],
        event["summary"], choice.get("next_scene_id"), int(day_index), created_at,
        participants=participants,
    )


def creative_life_history(story_id=None, limit=20):
    """Expose durable story outcomes for diagnostics and owner-facing tests."""
    return get_skaz_creative_story_events(story_id=story_id, limit=limit)

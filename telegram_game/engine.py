from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from typing import Any

from .models import Campaign, Choice, GameSession, Scene


class GameActionError(ValueError):
    pass


@dataclass(frozen=True)
class TurnResult:
    session: GameSession
    scene: Scene | None
    choice: Choice
    event: dict[str, Any]


def _normalise_text(value: str) -> str:
    value = str(value or "").casefold().replace("ё", "е")
    value = re.sub(r"[^\w\s-]", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def requirement_met(state: dict[str, Any], requirement: dict[str, Any]) -> bool:
    """Check one authored requirement against player state; never mutates state."""
    kind = str(requirement.get("type") or "")
    if kind == "flag":
        key = str(requirement.get("key") or "")
        result = state.get("flags", {}).get(key) == requirement.get("value", True)
    elif kind == "has_item":
        item = state.get("inventory", {}).get(str(requirement.get("item_id") or ""))
        quantity = requirement.get("quantity", 1)
        result = bool(item) and item.get("quantity", 0) >= quantity
    elif kind == "knowledge":
        knowledge_id = str(requirement.get("knowledge_id") or "")
        statuses = requirement.get("status_in")
        result = any(
            row.get("knowledge_id") == knowledge_id
            and (not statuses or row.get("status") in statuses)
            for row in state.get("knowledge", [])
        )
    elif kind == "quest_status":
        quest = state.get("quests", {}).get(str(requirement.get("quest_id") or ""))
        result = bool(quest) and quest.get("status") == requirement.get("status")
    else:
        raise GameActionError("Unsupported requirement type")
    return (not result) if requirement.get("negate") else bool(result)


def is_choice_available(choice: Choice, state: dict[str, Any]) -> bool:
    return all(requirement_met(state, requirement) for requirement in choice.requires)


def available_choices(scene: Scene, state: dict[str, Any]) -> tuple[Choice, ...]:
    return tuple(choice for choice in scene.choices if is_choice_available(choice, state))


def resolve_free_text(
    scene: Scene,
    text: str,
    state: dict[str, Any] | None = None,
) -> tuple[str, str | None]:
    """Resolve only exact authored aliases; never guess an irreversible action."""
    candidate = _normalise_text(text)
    if not candidate:
        return "empty", None
    choices = scene.choices if state is None else available_choices(scene, state)
    matches = {
        choice.choice_id
        for choice in choices
        if any(candidate == _normalise_text(alias) for alias in choice.aliases if alias)
    }
    if len(matches) == 1:
        return "matched", next(iter(matches))
    if len(matches) > 1:
        return "ambiguous", None
    return "unmatched", None


def _apply_effect(state: dict[str, Any], effect: dict[str, Any]) -> None:
    if not isinstance(effect, dict):
        raise GameActionError("Effect must be an object")
    kind = str(effect.get("type") or "")
    if kind == "set_flag":
        key = str(effect.get("key") or "").strip()
        if not key:
            raise GameActionError("Flag key is required")
        state["flags"][key] = copy.deepcopy(effect.get("value"))
    elif kind == "add_knowledge":
        knowledge_id = str(effect.get("knowledge_id") or "").strip()
        text = str(effect.get("text") or "").strip()
        source = str(effect.get("source") or "").strip()
        status = str(effect.get("status") or "observed")
        if not knowledge_id or not text or not source:
            raise GameActionError("Knowledge requires id, text and source")
        if status not in {"observed", "told", "rumor", "inference", "verified"}:
            raise GameActionError("Invalid knowledge status")
        rows = state["knowledge"]
        if not any(item.get("knowledge_id") == knowledge_id for item in rows):
            rows.append({
                "knowledge_id": knowledge_id,
                "text": text,
                "source": source,
                "status": status,
            })
    elif kind == "add_item":
        item_id = str(effect.get("item_id") or "").strip()
        name = str(effect.get("name") or "").strip()
        quantity = effect.get("quantity", 1)
        if not item_id or not name or not isinstance(quantity, int) or quantity < 1:
            raise GameActionError("Invalid inventory item")
        current = state["inventory"].get(item_id)
        if current and current.get("name") != name:
            raise GameActionError("Inventory item identity conflict")
        if current:
            current["quantity"] += quantity
        else:
            state["inventory"][item_id] = {"name": name, "quantity": quantity}
    elif kind == "remove_item":
        item_id = str(effect.get("item_id") or "").strip()
        quantity = effect.get("quantity", 1)
        current = state["inventory"].get(item_id)
        if not item_id or not isinstance(quantity, int) or quantity < 1 or not current:
            raise GameActionError("Item is not available")
        if current["quantity"] < quantity:
            raise GameActionError("Not enough items")
        current["quantity"] -= quantity
        if current["quantity"] == 0:
            del state["inventory"][item_id]
    elif kind == "open_quest":
        quest_id = str(effect.get("quest_id") or "").strip()
        title = str(effect.get("title") or "").strip()
        if not quest_id or not title:
            raise GameActionError("Quest requires id and title")
        existing = state["quests"].get(quest_id)
        if existing and existing.get("status") == "completed":
            raise GameActionError("Completed quest cannot be reopened implicitly")
        state["quests"][quest_id] = {"title": title, "status": "active"}
    elif kind == "close_quest":
        quest_id = str(effect.get("quest_id") or "").strip()
        quest = state["quests"].get(quest_id)
        if not quest or quest.get("status") != "active":
            raise GameActionError("Active quest not found")
        outcome = str(effect.get("outcome") or "completed")
        if outcome not in {"completed", "failed", "abandoned"}:
            raise GameActionError("Invalid quest outcome")
        quest["status"] = outcome
    elif kind == "relationship_fact":
        npc_id = str(effect.get("npc_id") or "").strip()
        fact = str(effect.get("fact") or "").strip()
        source = str(effect.get("source") or "").strip()
        if not npc_id or not fact or not source:
            raise GameActionError("Relationship fact requires npc, fact and source")
        person = state["relationships"].setdefault(npc_id, {"facts": []})
        if not any(item.get("fact") == fact for item in person["facts"]):
            person["facts"].append({"fact": fact, "source": source})
    elif kind == "add_thread":
        thread_id = str(effect.get("thread_id") or "").strip()
        title = str(effect.get("title") or "").strip()
        if not thread_id or not title:
            raise GameActionError("Thread requires id and title")
        if not any(item.get("thread_id") == thread_id for item in state["threads"]):
            state["threads"].append({"thread_id": thread_id, "title": title, "status": "open"})
    elif kind == "close_thread":
        thread_id = str(effect.get("thread_id") or "").strip()
        thread = next((item for item in state["threads"] if item.get("thread_id") == thread_id), None)
        if not thread or thread.get("status") != "open":
            raise GameActionError("Open thread not found")
        thread["status"] = "closed"
    else:
        raise GameActionError("Unsupported effect type")


def apply_choice(campaign: Campaign, session: GameSession, choice_id: str) -> TurnResult:
    """Apply one authored choice to a copy of the session; persistence is a separate transaction."""
    campaign.validate()
    if session.campaign_id != campaign.campaign_id:
        raise GameActionError("Session belongs to another campaign")
    if session.status != "active":
        raise GameActionError("Session is not active")
    scene = campaign.scenes.get(session.scene_id)
    if scene is None:
        raise GameActionError("Current scene does not exist")
    choice = next((item for item in scene.choices if item.choice_id == choice_id), None)
    if choice is None or not is_choice_available(choice, session.state):
        raise GameActionError("Choice is not available in the current scene")

    updated = copy.deepcopy(session)
    updated.state = copy.deepcopy(session.state)
    for effect in choice.effects:
        _apply_effect(updated.state, effect)

    if choice.next_scene_id is not None:
        updated.scene_id = choice.next_scene_id
        next_scene = campaign.scenes[choice.next_scene_id]
        if next_scene.terminal:
            updated.status = "completed"
    else:
        updated.status = "completed"
        next_scene = None
    updated.version += 1
    event = {
        "campaign_id": campaign.campaign_id,
        "scene_id": scene.scene_id,
        "choice_id": choice.choice_id,
        "next_scene_id": choice.next_scene_id,
        "summary": str(choice.label),
        "skaz_reply": str(choice.skaz_reply),
        "advice_resolution": choice.advice_resolution,
        "version": updated.version,
    }
    return TurnResult(updated, next_scene, choice, event)

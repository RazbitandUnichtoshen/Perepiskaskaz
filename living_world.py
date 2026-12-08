"""Catch up Skaz's independent daily life, even when nobody opens the amulet."""
from datetime import datetime, timedelta, timezone

from adventures import daily_adventure
from npc_life import daily_npc_life, npc_life_snapshot, format_acquaintances, format_npc_day_report
from storage import (get_skaz_adventure, get_skaz_world_state, save_skaz_world_state,
                     save_skaz_life_ledger, get_skaz_life_ledger, get_skaz_npc_encounter)
from world import location_id_for_day, next_location_id, world_snapshot, world_snapshot_for_day
from skaz_projects import advance_skaz_projects, ensure_skaz_projects, get_skaz_projects, get_skaz_project_log, format_projects_context, maybe_create_skaz_life_choice
from npc_goals import advance_npc_goals, get_known_npc_goals, format_known_npc_goals
from canon_history import (format_skaz_canon_history_context, format_canon_scene_opportunity,
                           get_skaz_canon_stories)
from creative_life import advance_creative_life_offscreen
from interworld_research import (ensure_interworld_notebook, advance_interworld_research,
                                  advance_interworld_artifact, advance_interworld_artifact_actions,
                                  format_interworld_context, get_interworld_notebook)


def _utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _npc_goal_encounters(npc_result):
    """Return all real in-person contacts that may reveal a resident's goals."""
    encounters = []
    chance_encounter = (npc_result or {}).get("encounter")
    if chance_encounter:
        encounters.append(chance_encounter)
    encounters.extend(
        outcome for outcome in (npc_result or {}).get("meeting_outcomes", [])
        if outcome.get("status") == "met"
    )
    return encounters


def advance_living_world(now=None):
    """Persist every elapsed in-world day exactly once and return today's state.

    One real 24-hour period equals one day in Skaz's world. Missed days are
    replayed in order after downtime, so travel and acquaintances do not jump.
    """
    now = _utc(now or datetime.now(timezone.utc))
    current = world_snapshot(now)
    state = get_skaz_world_state() or {}
    try:
        anchor = _utc(datetime.fromisoformat(state["anchor_utc"]))
    except (KeyError, TypeError, ValueError):
        anchor = now
    target_day = int(current["day_index"])
    last_tick = int(state.get("life_tick_day", -1))
    first_day = max(0, last_tick + 1)
    advanced = 0
    ensure_skaz_projects(target_day, now.isoformat())
    ensure_interworld_notebook(now.isoformat())

    if first_day <= target_day:
        seed = state.get("seed", "skaz-living-world-v2")
        location_id = location_id_for_day(first_day - 1, seed) if first_day else 0
        for day in range(first_day, target_day + 1):
            daily_snapshot = world_snapshot_for_day(day, location_id)
            event_time = anchor + timedelta(days=day, hours=12)
            daily_event = daily_adventure(day, now=event_time, snapshot=daily_snapshot)
            npc_result = daily_npc_life(daily_snapshot, event_time.isoformat(), daily_event)
            advance_npc_goals(day, daily_event, _npc_goal_encounters(npc_result), event_time.isoformat())
            # Creative NPCs continue their authored lives while Skaz is away.
            # These facts enter a separate world ledger and are not personal memories
            # until a later scene lets a character tell him.
            advance_creative_life_offscreen(day, event_time.isoformat())
            project_events = advance_skaz_projects(day, get_skaz_adventure(day), daily_snapshot, event_time.isoformat())
            research_event = advance_interworld_research(day, daily_snapshot, daily_event, event_time.isoformat())
            artifact_event = advance_interworld_artifact(day, daily_snapshot, daily_event, event_time.isoformat())
            artifact_actions = advance_interworld_artifact_actions(day, event_time.isoformat())
            maybe_create_skaz_life_choice(day, daily_event, daily_snapshot, event_time.isoformat())
            ledger_entries = [{"kind": "daily", "summary": daily_event["summary"]}]
            # Owner-created calendar events become part of the immutable world ledger
            # when their in-world day arrives; due does not mean attendance occurred.
            from owner_panel import advance_owner_panel_events
            ledger_entries.extend(advance_owner_panel_events(day, event_time.isoformat()))
            encounter = npc_result.get("encounter")
            if encounter:
                ledger_entries.append({"kind": "meeting", "summary": (
                    f"Встретил {encounter['npc_name']} в «{encounter['location']}»: {encounter['scene']}"
                )})
            for outcome in npc_result.get("meeting_outcomes", []):
                if outcome.get("status") == "met":
                    ledger_entries.append({"kind": "meeting", "summary": (
                        f"Состоялась назначенная встреча с {outcome['npc_name']} в «{outcome['location']}»"
                    )})
                else:
                    ledger_entries.append({"kind": "missed_meeting", "summary": (
                        f"{outcome['npc_name']} ждал Сказа в «{outcome['location']}», но встреча сорвалась"
                    )})
            for event in project_events or []:
                ledger_entries.append({"kind": "project", "summary": (
                    f"{event['title']}: {event['description']}"
                )})
            if research_event:
                ledger_entries.append({"kind": "research", "summary": (
                    f"{research_event['title']}: {research_event['finding']}"
                )})
            if artifact_event:
                ledger_entries.append({"kind": "interworld_artifact", "summary": (
                    f"Найдена странная вещь: {artifact_event['name']} — {artifact_event['object']}. "
                    f"{artifact_event['clue']}"
                )})
            for action in artifact_actions or []:
                ledger_entries.append({"kind": "interworld_consequence", "summary": action["summary"]})
            save_skaz_life_ledger(day, ledger_entries, event_time.isoformat())
            state = get_skaz_world_state() or state
            state["life_tick_day"] = day
            state["life_tick_at"] = now.isoformat()
            save_skaz_world_state(state, now.isoformat())
            advanced += 1
            location_id = next_location_id(location_id, day + 1, seed)

    adventure = get_skaz_adventure(target_day)
    if adventure is None:
        adventure = daily_adventure(target_day, snapshot=current)
    npc_state = npc_life_snapshot(current)
    npc_state['known_goals'] = get_known_npc_goals()
    backfill_life_ledger(target_day)
    return {
        "snapshot": current,
        "adventure": adventure,
        "npc_life": npc_state,
        "projects": get_skaz_projects(),
        "project_log": get_skaz_project_log(limit=8),
        "interworld_context": format_interworld_context(),
        "canon_history_context": format_skaz_canon_history_context(target_day),
        "canon_scene_opportunity": format_canon_scene_opportunity(current, target_day),
        "life_ledger_context": format_life_ledger_context(target_day),
        "advanced_days": advanced,
    }


def backfill_life_ledger(day_index, days=30):
    """Rebuild recent daily ledger rows from already persisted, factual life records."""
    target = int(day_index)
    first = max(0, target - max(1, min(int(days), 60)) + 1)
    existing = {
        row["day_index"] for row in get_skaz_life_ledger(day_index=target, limit=60)
    }
    project_log = get_skaz_project_log(limit=100)
    research_entries = get_interworld_notebook()
    for day in range(first, target + 1):
        if day in existing:
            continue
        adventure = get_skaz_adventure(day)
        if not adventure:
            continue
        entries = [{"kind": "daily", "summary": adventure["summary"]}]
        encounter = get_skaz_npc_encounter(day)
        if encounter:
            entries.append({"kind": "meeting", "summary": (
                f"Встретил {encounter['npc_name']} в «{encounter['location']}»: {encounter['scene']}"
            )})
        for event in project_log:
            if int(event.get("day_index", -1)) == day:
                entries.append({"kind": "project", "summary": (
                    f"{event.get('project_slug', 'Долгое дело')}: {event['description']}"
                )})
        for event in research_entries:
            if int(event.get("day_index", -1)) == day:
                entries.append({"kind": "research", "summary": (
                    f"{event['title']}: {event['finding']}"
                )})
        for event in get_skaz_canon_stories(day_index=day, limit=100):
            if int(event.get("day_index", -1)) == day:
                entries.append({"kind": "canon_character", "summary": (
                    f"Личный эпизод с {event['character_name']}: {event['summary']}"
                )})
        save_skaz_life_ledger(day, entries, adventure.get("created_at", ""))
        existing.add(day)


def format_life_ledger_context(day_index=None, limit=8):
    """Give the model a concise, chronological record of lived events, not guesses."""
    rows = get_skaz_life_ledger(day_index=day_index, limit=limit)
    if not rows:
        return "ОБЩАЯ ЛЕТОПИСЬ ЖИЗНИ СКАЗА: пока нет записей."
    lines = ["ОБЩАЯ ЛЕТОПИСЬ ЖИЗНИ СКАЗА (только сохранённые события, не книжный канон):"]
    for row in rows:
        lines.append(f"День {int(row['day_index']) + 1}:")
        for entry in row.get("entries", []):
            lines.append(f"- [{entry['kind']}] {entry['summary']}")
    lines.append(
        "Считай эти записи устойчивыми фактами прошлого. Не меняй их задним числом, "
        "не добавляй к ним участников или подробности, которых в записи нет. "
        "Тихий день тоже является частью истории."
    )
    return "\n".join(lines)


def format_life_report(state=None):
    """A compact in-character status report for the /life command."""
    state = state or advance_living_world()
    snapshot = state["snapshot"]
    day = int(snapshot["day_index"])
    lines = [
        f"У нас сейчас год {snapshot['year']}, сезон «{snapshot['season']}», день {snapshot['day_of_season']}.",
        f"Местное время — {snapshot['time']}. Я нахожусь: {snapshot['location']}.",
        f"За окном: {snapshot['weather']}.",
        f"Сегодняшнее дело: {state['adventure']['summary']}",
    ]
    recent = []
    for previous_day in range(day - 1, max(-1, day - 4), -1):
        event = get_skaz_adventure(previous_day)
        if event:
            recent.append(f"День {previous_day + 1}: {event['summary']}")
    if recent:
        lines.append("Последние дни:\n" + "\n".join(f"• {item}" for item in recent))
    lines.append(format_acquaintances())
    lines.append(format_npc_day_report(state.get('npc_life', {})))
    known_goals = format_known_npc_goals(state.get('npc_life', {}).get('known_goals', []))
    if known_goals:
        lines.append(known_goals)
    lines.append(format_projects_context(state.get('projects'), state.get('project_log')))
    lines.append(format_life_ledger_context(day))
    canon_history = state.get("canon_history_context") or format_skaz_canon_history_context(day)
    if canon_history:
        lines.append(canon_history)
    if state.get("canon_scene_opportunity"):
        lines.append(state["canon_scene_opportunity"])
    lines.append("Амулет пока держит окно открытым. Если я пропаду из беседы, это ещё не значит, что в моём мире остановилось время.")
    return "\n\n".join(lines)

"""Catch up Skaz's independent daily life, even when nobody opens the amulet."""
from datetime import datetime, timedelta, timezone

from adventures import daily_adventure
from npc_life import daily_npc_life, npc_life_snapshot, format_acquaintances, format_npc_day_report
from storage import get_skaz_adventure, get_skaz_world_state, save_skaz_world_state
from world import location_id_for_day, next_location_id, world_snapshot, world_snapshot_for_day
from skaz_projects import advance_skaz_projects, ensure_skaz_projects, get_skaz_projects, get_skaz_project_log, format_projects_context, maybe_create_skaz_life_choice
from npc_goals import advance_npc_goals, get_known_npc_goals, format_known_npc_goals
from canon_history import format_skaz_canon_history_context, format_canon_scene_opportunity
from interworld_research import ensure_interworld_notebook, advance_interworld_research, format_interworld_context


def _utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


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
            advance_npc_goals(day, daily_event, npc_result.get('encounter'), event_time.isoformat())
            advance_skaz_projects(day, get_skaz_adventure(day), daily_snapshot, event_time.isoformat())
            advance_interworld_research(day, daily_snapshot, daily_event, event_time.isoformat())
            maybe_create_skaz_life_choice(day, daily_event, daily_snapshot, event_time.isoformat())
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
    return {
        "snapshot": current,
        "adventure": adventure,
        "npc_life": npc_state,
        "projects": get_skaz_projects(),
        "project_log": get_skaz_project_log(limit=8),
        "interworld_context": format_interworld_context(),
        "canon_history_context": format_skaz_canon_history_context(target_day),
        "canon_scene_opportunity": format_canon_scene_opportunity(current, target_day),
        "advanced_days": advanced,
    }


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
    canon_history = state.get("canon_history_context") or format_skaz_canon_history_context(day)
    if canon_history:
        lines.append(canon_history)
    if state.get("canon_scene_opportunity"):
        lines.append(state["canon_scene_opportunity"])
    lines.append("Амулет пока держит окно открытым. Если я пропаду из беседы, это ещё не значит, что в моём мире остановилось время.")
    return "\n\n".join(lines)

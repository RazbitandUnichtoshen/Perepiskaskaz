import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage
import world
from adventures import daily_adventure, format_adventure_context

def setup_db(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "living-world.db")
    storage.init_db()

def test_location_is_not_a_fixed_hourly_timetable(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    start = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
    morning = world.world_snapshot(start)
    evening = world.world_snapshot(start + timedelta(hours=9))
    assert morning["location"] == evening["location"]
    assert morning["location"] in {x["name"] for x in world.LOCATIONS}
    # A new simulated day can have a different itinerary/location.
    places = {world.world_snapshot(start + timedelta(days=i))["location"] for i in range(20)}
    assert len(places) > 4

def test_world_contains_places_beyond_kagalot(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    snap = world.world_snapshot(datetime(2026, 12, 3, tzinfo=timezone.utc))
    assert any(x["region"] != "Кагалот" for x in world.LOCATIONS)
    assert snap["nearby"]
    assert snap["region"]

def test_world_news_has_source_and_uncertainty_or_is_unknown(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    start = datetime(2026, 12, 3, tzinfo=timezone.utc)
    snapshots = [world.world_snapshot(start + timedelta(days=i)) for i in range(15)]
    known = [s["news"] for s in snapshots if s["news"]]
    assert known
    assert all(n["source"] and n["confidence"] and n["place"] for n in known)
    assert any(s["news"] is None for s in snapshots)

def test_daily_life_has_quiet_days_and_persistent_events(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    events = [daily_adventure(i) for i in range(80)]
    assert any(e["kind"] == "quiet" for e in events)
    assert any(e["kind"] == "journey" for e in events)
    assert daily_adventure(12) == events[12]
    assert "тихий день" in format_adventure_context(events[12]).lower() or events[12]["kind"] != "quiet"

def test_world_context_marks_bot_only_geography_and_rumours(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    snap = world.world_snapshot(datetime(2026, 12, 3, tzinfo=timezone.utc))
    context = world.format_world_context(snap)
    assert "не книжный канон" in context
    assert "Источник:" in context or "пока не услышал" in context

def test_npc_encounters_are_persistent_and_do_not_farm_relationships(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from npc_life import daily_npc_life, NPCS, format_npc_context, format_acquaintances
    life=None
    chosen_day=None
    for day in range(100):
        candidate=daily_npc_life({"day_index":day,"location":"Соляной ряд"})
        if candidate["encounter"]:
            life=candidate; chosen_day=day; break
    assert life is not None
    npc_id=life["encounter"]["npc_id"]
    assert npc_id in NPCS
    before=next(x["encounters"] for x in life["relationships"] if x["npc_id"]==npc_id)
    again=daily_npc_life({"day_index":chosen_day,"location":"Соляной ряд"})
    after=next(x["encounters"] for x in again["relationships"] if x["npc_id"]==npc_id)
    assert before==after
    assert again["encounter"]["location"]=="Соляной ряд"
    assert "СЕГОДНЯШНЯЯ ВСТРЕЧА" in format_npc_context(again)
    assert "С кем Сказ уже знаком" in format_acquaintances()


def test_npc_relationship_grows_only_after_distinct_days(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter, get_skaz_npc_relationships, get_skaz_npc_history
    for day in (2,4,6,8,10):
        record_skaz_npc_encounter(day,"rem","Рем","Нижний край","Поговорили",f"day-{day}")
    record_skaz_npc_encounter(10,"rem","Рем","Соляной ряд","Другой текст","replay")
    relation=get_skaz_npc_relationships()[0]
    assert relation["encounters"]==5
    assert relation["bond"]=="приятели"
    assert len(get_skaz_npc_history("rem",20))==5



def test_npcs_can_initiate_persistent_events_without_repeating_them(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (record_skaz_npc_encounter, get_skaz_npc_events,
                         create_skaz_npc_event, resolve_skaz_npc_event)
    from npc_life import daily_npc_life, format_npc_context
    record_skaz_npc_encounter(1,"rem","Рем","Нижний край","Познакомились","day-1")
    event=create_skaz_npc_event("rem","Рем",3,"request","Просьба Рема",
                                "Попросил заглянуть в мастерскую","day-3")
    again=create_skaz_npc_event("rem","Рем",3,"rumor","Другая версия",
                                "Не должна заменить первое событие","replay")
    assert again["id"]==event["id"]
    assert again["title"]=="Просьба Рема"
    life=daily_npc_life({"day_index":3,"location":"Нижний край"})
    context=format_npc_context(life)
    assert "Просьба Рема" in context
    assert len(get_skaz_npc_events())==1
    assert resolve_skaz_npc_event(event["id"])
    assert get_skaz_npc_events()==[]


def test_mara_is_canonical_and_not_assigned_an_invented_inn(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from npc_life import NPCS, available_npcs, daily_npc_life, format_npc_context

    mara = NPCS["mara"]
    assert mara["canonical"] is True
    assert mara["name"] == "Мара"
    assert "жена Гарта" in mara["role"]
    assert "постоялого двора" not in mara["role"]
    assert "не установлены" in mara["detail"]
    assert "mara" not in available_npcs({"region": "за Кагалотом"})
    assert "mara" not in available_npcs({"region": "Кагалот"})

    # A canon character is never selected while Skaz is outside Kagalot.
    for region in ("за Кагалотом", "Кагалот"):
        assert "mara" not in available_npcs({"region": region})
    for day in range(100):
        life = daily_npc_life({
            "day_index": day, "location": "Кагалот", "region": "Кагалот"
        })
        if life["encounter"]:
            assert life["encounter"]["npc_id"] != "mara"


def test_mara_context_preserves_canon_boundaries():
    from npc_life import format_npc_context

    context = format_npc_context({
        "relationships": [],
        "encounter": {
            "day_index": 1, "npc_id": "mara", "npc_name": "Мара",
            "location": "Соляной ряд", "scene": "перекинулись парой слов",
        },
        "initiatives": [],
    })
    assert "канонический персонаж" in context
    assert "Не придумывай ей биографию" in context


def test_people_profile_shows_history_and_open_requests(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter, create_skaz_npc_event
    from npc_life import format_npc_profile

    record_skaz_npc_encounter(2, "rem", "Рем", "Нижний край",
                              "Поговорили о старых книгах", "day-2")
    record_skaz_npc_encounter(5, "rem", "Рем", "Соляной ряд",
                              "Рем передал странную записку", "day-5")
    event = create_skaz_npc_event(
        "rem", "Рем", 6, "request", "Просьба Рема",
        "Заглянуть в мастерскую после заката", "day-6"
    )

    profile = format_npc_profile("Рем")
    assert "Встреч: 2" in profile
    assert "Поговорили о старых книгах" in profile
    assert "Просьба Рема" in profile
    assert f"/people_done {event['id']}" in profile


def test_people_profile_does_not_invent_mara_history(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from npc_life import format_npc_profile

    profile = format_npc_profile("Мара")
    assert "жена Гарта" in profile
    assert "пока нет записанных встреч" in profile
    assert "дальнейшую судьбу" not in profile or "не устанавливает" in profile


def test_promises_are_explicit_and_change_trust_once(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (record_skaz_npc_encounter, create_skaz_npc_event,
                         create_skaz_npc_promise, resolve_skaz_npc_promise,
                         get_skaz_npc_relationships, get_skaz_npc_promises)
    record_skaz_npc_encounter(1, "rem", "Рем", "Нижний край", "Познакомились", "day-1")
    event = create_skaz_npc_event("rem", "Рем", 2, "request", "Просьба", "Помочь", "day-2")
    promise = create_skaz_npc_promise(event["id"], "Принесу крепкую нить", "promise")
    assert promise["status"] == "open"
    assert get_skaz_npc_promises("open")[0]["promise_text"] == "Принесу крепкую нить"
    assert resolve_skaz_npc_promise(promise["id"], "kept", "done") is True
    assert resolve_skaz_npc_promise(promise["id"], "kept", "again") is False
    assert get_skaz_npc_relationships()[0]["trust"] == 2
    assert get_skaz_npc_promises("kept")[0]["status"] == "kept"


def test_broken_promise_and_favors_affect_trust(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (record_skaz_npc_encounter, create_skaz_npc_event,
                         create_skaz_npc_promise, resolve_skaz_npc_promise,
                         record_skaz_npc_favor, get_skaz_npc_relationships, get_skaz_npc_deeds)
    record_skaz_npc_encounter(1, "rem", "Рем", "Нижний край", "Познакомились", "day-1")
    event = create_skaz_npc_event("rem", "Рем", 2, "request", "Просьба", "Помочь", "day-2")
    promise = create_skaz_npc_promise(event["id"], "Помочь", "promise")
    assert resolve_skaz_npc_promise(promise["id"], "broken", "broken") is True
    assert record_skaz_npc_favor("rem", "helped", "Починил стол", "favor")["trust"] == -1
    assert record_skaz_npc_favor("rem", "help_received", "Рем помог", "return")["trust"] == 0
    assert len(get_skaz_npc_deeds("rem")) == 3

def test_debts_are_persistent_and_settled_once(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter, create_skaz_npc_debt, get_skaz_npc_debts, settle_skaz_npc_debt, get_skaz_npc_relationships, get_skaz_npc_deeds
    record_skaz_npc_encounter(1, 'rem', 'Рем', 'Нижний край', 'Познакомились', 'day-1')
    debt = create_skaz_npc_debt('rem', 'skaz', 'вернуть одолженную книгу', 'debt')
    assert debt['status'] == 'open'
    assert get_skaz_npc_debts('open', npc_id='rem')[0]['description'] == 'вернуть одолженную книгу'
    assert settle_skaz_npc_debt(debt['id'], 'paid') is True
    assert settle_skaz_npc_debt(debt['id'], 'again') is False
    assert get_skaz_npc_debts('open') == []
    assert get_skaz_npc_debts('settled')[0]['id'] == debt['id']
    assert get_skaz_npc_relationships()[0]['trust'] == 1
    assert get_skaz_npc_deeds('rem')[-1]['deed_type'] == 'debt_settled'

def test_npc_context_changes_tone_with_recorded_trust(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from npc_life import format_npc_context
    life = {'relationships': [{'npc_id': 'rem', 'npc_name': 'Рем', 'encounters': 2, 'bond': 'знакомые', 'trust': -3, 'last_location': 'Нижний край'}], 'initiatives': [], 'promises': []}
    context = format_npc_context(life)
    assert 'помнит неприятное' in context
    life['relationships'][0]['trust'] = 6
    context = format_npc_context(life)
    assert 'доверяет заметно больше' in context


def test_npc_profile_lists_outstanding_debts(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter, create_skaz_npc_debt
    from npc_life import format_npc_profile
    record_skaz_npc_encounter(1, 'rem', 'Рем', 'Нижний край', 'Познакомились', 'day-1')
    debt = create_skaz_npc_debt('rem', 'skaz', 'вернуть книгу', 'debt')
    profile = format_npc_profile('Рем')
    assert 'Невозвращённые долги' in profile
    assert f'/debt_paid {debt["id"]}' in profile

def test_npc_initiatives_are_personalized_and_respect_trust_and_cooldown(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter, create_skaz_npc_event, get_skaz_npc_last_event_day
    from npc_life import _initiative_options

    record_skaz_npc_encounter(1, "rem", "Рем", "Нижний край", "Познакомились", "day-1")
    assert any("водяной меткой" in option[2] for option in _initiative_options("rem", 6))
    assert all(option[0] == "rumor" for option in _initiative_options("rem", -4))
    assert all(option[0] != "offer" for option in _initiative_options("tirsa", 3))

    event = create_skaz_npc_event("rem", "Рем", 4, "message", "Записка", "Текст", "day-4")
    assert event
    assert get_skaz_npc_last_event_day("rem") == 4


def test_canonical_mara_has_no_independent_initiative_options():
    from npc_life import NPCS, _initiative_options
    assert NPCS["mara"]["canonical"] is True
    assert _initiative_options("mara", 10) == []



def test_npc_meeting_is_accepted_waited_for_and_resolved_once(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        record_skaz_npc_encounter, create_skaz_npc_event,
        create_skaz_npc_meeting, advance_skaz_npc_meetings,
        get_skaz_npc_meetings, get_skaz_npc_relationships,
    )
    from npc_life import format_npc_context

    record_skaz_npc_encounter(1, "rem", "Рем", "Нижний край", "Познакомились", "day-1")
    event = create_skaz_npc_event(
        "rem", "Рем", 2, "meeting", "Рем хочет встретиться",
        "Предлагает поговорить", "day-2", location="Соляной ряд"
    )
    meeting = create_skaz_npc_meeting(event["id"], "accepted")
    assert meeting["scheduled_day"] == 3
    assert meeting["location"] == "Соляной ряд"
    assert create_skaz_npc_meeting(event["id"], "replay")["id"] == meeting["id"]
    assert advance_skaz_npc_meetings(3, "Серый тракт", "day-3") == []
    assert len(get_skaz_npc_meetings("waiting")) == 1
    assert advance_skaz_npc_meetings(4, "Соляной ряд", "day-4")[0]["status"] == "met"
    assert advance_skaz_npc_meetings(4, "Соляной ряд", "replay") == []
    assert get_skaz_npc_meetings("waiting") == []
    assert get_skaz_npc_relationships()[0]["trust"] == 1
    from storage import get_skaz_life_ledger
    meeting_entries = [
        item for row in get_skaz_life_ledger(day_index=4, limit=10)
        for item in row["entries"] if item["kind"] == "npc_meeting_met"
    ]
    assert len(meeting_entries) == 1
    assert "Рем" in meeting_entries[0]["summary"]
    context = format_npc_context({
        "relationships": [], "encounter": None, "initiatives": [],
        "meetings": [], "meeting_outcomes": [{
            "npc_name": "Рем", "location": "Соляной ряд", "status": "met"
        }]
    })
    assert "ВСТРЕЧА СОСТОЯЛАСЬ" in context


def test_missed_npc_meeting_has_a_consequence_and_does_not_repeat(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        record_skaz_npc_encounter, create_skaz_npc_event,
        create_skaz_npc_meeting, advance_skaz_npc_meetings,
        get_skaz_npc_relationships,
    )
    record_skaz_npc_encounter(1, "tirsa", "Тирса", "Соляной ряд", "Познакомились", "day-1")
    event = create_skaz_npc_event(
        "tirsa", "Тирса", 2, "meeting", "Тирса зовёт",
        "Предлагает поговорить", "day-2", location="Соляной ряд"
    )
    create_skaz_npc_meeting(event["id"], "accepted")
    assert advance_skaz_npc_meetings(3, "Серый тракт", "day-3") == []
    assert advance_skaz_npc_meetings(4, "Серый тракт", "day-4") == []
    assert advance_skaz_npc_meetings(5, "Серый тракт", "day-5")[0]["status"] == "missed"
    assert advance_skaz_npc_meetings(6, "Соляной ряд", "day-6") == []
    assert get_skaz_npc_relationships()[0]["trust"] == -1


def test_meeting_invitations_are_character_specific_and_trust_gated():
    from npc_life import _initiative_options
    assert any(option[0] == "meeting" and "Нижний край" in option[2]
               for option in _initiative_options("rem", 5, "Нижний край"))
    assert all(option[0] != "meeting"
               for option in _initiative_options("rem", 1, "Нижний край"))
    assert _initiative_options("mara", 10, "Кагалот") == []


def test_canonical_mara_cannot_create_bot_meeting(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import create_skaz_npc_event
    from npc_life import accept_npc_meeting
    event = create_skaz_npc_event(
        "mara", "Мара", 3, "meeting", "Встреча", "Не должна быть принята",
        "day-3", location="Кагалот"
    )
    assert accept_npc_meeting(event["id"], "now") is None



def test_meeting_invitation_shows_accept_and_decline_commands(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter, create_skaz_npc_event
    from npc_life import format_npc_profile, format_npc_context
    record_skaz_npc_encounter(1, "rem", "Рем", "Нижний край", "Познакомились", "day-1")
    event = create_skaz_npc_event(
        "rem", "Рем", 2, "meeting", "Рем хочет встретиться",
        "Предлагает увидеться", "day-2", location="Нижний край"
    )
    profile = format_npc_profile("Рем")
    assert f"/meet_accept {event['id']}" in profile
    assert f"/meet_decline {event['id']}" in profile
    context = format_npc_context({
        "relationships": [], "encounter": None, "initiatives": [event],
        "meetings": [], "meeting_outcomes": []
    })
    assert f"/meet_accept {event['id']}" in context


def test_world_snapshot_for_past_day_reconstructs_the_same_route(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from world import world_snapshot_for_day
    start = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
    world.world_snapshot(start)
    for day in range(12):
        expected = world.world_snapshot(start + timedelta(days=day))
        historical = world_snapshot_for_day(day)
        assert historical["location"] == expected["location"]
        assert historical["weather"] == expected["weather"]
        assert historical["event"] == expected["event"]



def test_added_western_locations_are_reachable_from_the_road_network(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from world import LOCATIONS, _WORLD_ADJACENCY

    reachable = {0}
    frontier = [0]
    while frontier:
        current = frontier.pop()
        for neighbor in _WORLD_ADJACENCY.get(current, ()):
            if neighbor not in reachable:
                reachable.add(neighbor)
                frontier.append(neighbor)

    assert len(LOCATIONS) == 17
    assert {15, 16}.issubset(reachable)
    assert 15 in _WORLD_ADJACENCY[11]
    assert 16 in _WORLD_ADJACENCY[11]

def test_living_world_catches_up_each_missed_day_once(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from living_world import advance_living_world
    from storage import get_skaz_adventure, get_skaz_world_state
    start = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)

    first = advance_living_world(start)
    assert first["advanced_days"] == 1
    assert get_skaz_adventure(0) is not None

    later = advance_living_world(start + timedelta(days=3))
    assert later["advanced_days"] == 3
    assert all(get_skaz_adventure(day) is not None for day in range(4))
    assert get_skaz_world_state()["life_tick_day"] == 3

    replay = advance_living_world(start + timedelta(days=3))
    assert replay["advanced_days"] == 0
    assert replay["adventure"] == later["adventure"]
    assert get_skaz_world_state()["life_tick_day"] == 3



def test_living_world_recovers_after_ledger_commit_before_day_checkpoint(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    import living_world
    from storage import get_skaz_adventure, get_skaz_life_ledger, get_skaz_world_state

    start = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
    first = living_world.advance_living_world(start)
    assert first["advanced_days"] == 1

    original_save = living_world.save_skaz_world_state
    failed = {"value": False}

    def fail_once_after_ledger(state, updated_at, state_key="main"):
        if int(state.get("life_tick_day", -1)) == 1 and not failed["value"]:
            failed["value"] = True
            raise RuntimeError("simulated process stop before daily checkpoint")
        return original_save(state, updated_at, state_key)

    monkeypatch.setattr(living_world, "save_skaz_world_state", fail_once_after_ledger)
    try:
        living_world.advance_living_world(start + timedelta(days=1))
    except RuntimeError as error:
        assert "simulated process stop" in str(error)
    else:
        raise AssertionError("the simulated crash should interrupt the day checkpoint")

    assert get_skaz_adventure(1) is not None
    ledger_before = [row for row in get_skaz_life_ledger(day_index=1, limit=5) if row["day_index"] == 1]
    assert len(ledger_before) == 1
    assert get_skaz_world_state()["life_tick_day"] == 0

    monkeypatch.setattr(living_world, "save_skaz_world_state", original_save)
    resumed = living_world.advance_living_world(start + timedelta(days=1))
    assert resumed["advanced_days"] == 1
    assert get_skaz_world_state()["life_tick_day"] == 1
    assert [row for row in get_skaz_life_ledger(day_index=1, limit=5) if row["day_index"] == 1] == ledger_before

    replay = living_world.advance_living_world(start + timedelta(days=1))
    assert replay["advanced_days"] == 0
    assert [row for row in get_skaz_life_ledger(day_index=1, limit=5) if row["day_index"] == 1] == ledger_before



def test_living_world_applies_due_artifact_advice_and_records_ledger_event(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    import living_world
    import interworld_research as research
    from storage import (
        create_skaz_artifact_consultation_prompt, record_skaz_artifact_advice,
        resolve_skaz_artifact_consultation, get_skaz_life_ledger,
    )

    start = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
    living_world.advance_living_world(start)
    artifact = research.advance_interworld_artifact(
        3, {"location": "Сухой Поворот", "region": "западные дороги"}, {}, "day-3"
    )
    prompt = create_skaz_artifact_consultation_prompt(51, 51, artifact["id"], 9040, "day-3")
    record_skaz_artifact_advice(prompt["id"], "Покажи дощечку Рему, не вскрывай её.", "day-3")
    decision = research.classify_artifact_decision(
        artifact["id"], "Я принимаю совет: сначала покажу дощечку Рему."
    )
    resolve_skaz_artifact_consultation(
        prompt["id"], "Я принимаю совет: сначала покажу дощечку Рему.",
        0, "day-3", **decision
    )

    result = living_world.advance_living_world(start + timedelta(days=3))
    assert result["advanced_days"] == 3
    updated = next(item for item in research.get_interworld_artifacts() if item["id"] == artifact["id"])
    assert updated["last_action_key"] == "show_to_bookbinder"
    assert updated["research_log"]
    day_three = next(
        row for row in get_skaz_life_ledger(day_index=3, limit=30)
        if row["day_index"] == 3
    )
    assert any(entry["kind"] == "interworld_consequence" for entry in day_three["entries"])


def test_life_report_reads_calendar_and_recent_personal_events(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from living_world import advance_living_world, format_life_report
    start = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
    world.world_snapshot(start)  # establish the calendar before simulating elapsed days
    state = advance_living_world(start + timedelta(days=2))
    report = format_life_report(state)
    assert "год 1" in report
    assert "Местное время" in report
    assert "Сегодняшнее дело" in report
    assert "Последние дни" in report
    assert "Амулет" in report


def test_read_only_npc_life_snapshot_does_not_create_new_events(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from npc_life import npc_life_snapshot
    snap = world.world_snapshot(datetime(2026, 12, 3, 10, tzinfo=timezone.utc))
    before = storage.get_skaz_npc_events()
    npc_life_snapshot(snap)
    after = storage.get_skaz_npc_events()
    assert before == after



def test_quiet_days_reduce_random_encounters(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    import npc_life
    from storage import get_skaz_npc_history

    monkeypatch.setattr(npc_life, "_pick", lambda seed, label, size: 20 if label == "encounter-chance" else 0)
    quiet = npc_life.daily_npc_life(
        {"day_index": 20, "location": "Соляной ряд", "region": "Кагалот"},
        adventure={"kind": "quiet"},
    )
    assert quiet["encounter"] is None
    assert get_skaz_npc_history("rem", 10) == []

    ordinary = npc_life.daily_npc_life(
        {"day_index": 21, "location": "Соляной ряд", "region": "Кагалот"},
        adventure={"kind": "discovery"},
    )
    assert ordinary["encounter"] is not None


def test_acquaintance_routines_are_stable_and_exclude_canon_people(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter
    from npc_life import npc_life_snapshot, format_npc_context

    record_skaz_npc_encounter(3, "rem", "Рем", "Нижний край", "Поговорили", "day-3")
    record_skaz_npc_encounter(4, "mara", "Мара", "Кагалот", "Коротко поговорили", "day-4")
    snapshot = {"day_index": 8, "location": "Соляной ряд", "region": "Кагалот"}
    first = npc_life_snapshot(snapshot)
    second = npc_life_snapshot(snapshot)
    assert first["daily_routines"] == second["daily_routines"]
    assert {item["npc_id"] for item in first["daily_routines"]} == {"rem"}
    context = format_npc_context(first)
    routine_block = context.split("СЕГОДНЯШНИЕ ЗАНЯТИЯ ЗНАКОМЫХ", 1)[1]
    assert "Рем" in routine_block
    assert "Мара" not in routine_block


def test_daily_npc_life_exposes_routines_for_acquaintances(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter
    from npc_life import daily_npc_life

    record_skaz_npc_encounter(1, "tirsa", "Тирса", "Соляной ряд", "Познакомились", "day-1")
    state = daily_npc_life(
        {"day_index": 2, "location": "Соляной ряд", "region": "Кагалот"},
        adventure={"kind": "quiet"},
    )
    assert state["daily_routines"][0]["npc_id"] == "tirsa"
    assert state["daily_routines"][0]["place"]
    assert state["daily_routines"][0]["activity"]



def test_life_report_includes_known_acquaintance_routines(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from living_world import advance_living_world, format_life_report

    start = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
    world.world_snapshot(start)
    state = advance_living_world(start)
    state["npc_life"]["daily_routines"] = [{
        "npc_id": "rem", "npc_name": "Рем",
        "activity": "перебирает книги", "place": "переплётная",
        "day_index": state["snapshot"]["day_index"],
    }]
    report = format_life_report(state)
    assert "По привычному распорядку знакомые сегодня заняты своим" in report
    assert "Рем: перебирает книги" in report
    assert "лично видел каждого" in report



def test_random_npc_encounters_respect_daily_routine_geography():
    from npc_life import available_npcs

    routines = [
        {"npc_id": "rem", "place": "переплётная у Нижнего края"},
        {"npc_id": "tirsa", "place": "Соляной ряд"},
        {"npc_id": "vel", "place": "склады Нижнего края"},
        {"npc_id": "lior", "place": "Серый тракт"},
        {"npc_id": "ennek", "place": "пристань Тихой Заводи"},
    ]
    assert available_npcs({"location": "Тихая Заводь"}, routines) == ["ennek"]
    assert available_npcs({"location": "Квартал Охотников"}, routines) == []
    city_candidates = available_npcs({"location": "Соляной ряд"}, routines)
    assert "rem" in city_candidates
    assert "tirsa" in city_candidates
    assert "ennek" not in city_candidates
    road_candidates = available_npcs({"location": "Долгий Брод"}, routines)
    assert road_candidates == ["lior"]

def test_acquaintance_goals_progress_independently_and_reveal_only_after_meeting(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter
    from npc_goals import advance_npc_goals, get_known_npc_goals
    record_skaz_npc_encounter(1, "rem", "Рем", "Нижний край", "Познакомились", "day-1")
    # Search for a deterministic active day that advances Rem's private goal.
    for day in range(2, 80):
        advance_npc_goals(day, {"kind": "ordinary"}, None, f"day-{day}")
        with storage.connect() as db:
            row = db.execute("SELECT progress FROM skaz_npc_goals WHERE npc_id='rem'").fetchone()
        if row["progress"]:
            break
    assert row["progress"] > 0
    assert get_known_npc_goals() == []
    # The next encounter reveals accumulated progress and its source.
    advance_npc_goals(day + 1, {"kind": "quiet"},
                      {"npc_id": "rem"}, f"day-{day+1}")
    known = get_known_npc_goals()
    assert known
    assert all(item["discovery_source"] == "личная встреча" for item in known if item["description"])
    assert any("Рем" == item["npc_name"] for item in known)


def test_acquaintance_goal_day_is_idempotent(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter
    from npc_goals import advance_npc_goals
    record_skaz_npc_encounter(1, "tirsa", "Тирса", "Соляной ряд", "Познакомились", "day-1")
    for day in range(2, 80):
        advance_npc_goals(day, {"kind": "ordinary"}, None, f"day-{day}")
        with storage.connect() as db:
            row = db.execute("SELECT progress,last_progress_day FROM skaz_npc_goals WHERE npc_id='tirsa'").fetchone()
        if row["last_progress_day"] == day:
            break
    before = row["progress"]
    advance_npc_goals(day, {"kind": "ordinary"}, None, "replay")
    with storage.connect() as db:
        after = db.execute("SELECT progress,last_progress_day FROM skaz_npc_goals WHERE npc_id='tirsa'").fetchone()
    assert after["progress"] == before
    assert after["last_progress_day"] == day


def test_canonical_mara_never_receives_a_bot_side_goal(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter
    from npc_goals import advance_npc_goals
    record_skaz_npc_encounter(1, "mara", "Мара", "Кагалот", "Познакомились", "day-1")
    advance_npc_goals(2, {"kind": "ordinary"}, None, "day-2")
    with storage.connect() as db:
        rows = db.execute("SELECT npc_id FROM skaz_npc_goals").fetchall()
    assert "mara" not in [row["npc_id"] for row in rows]


def test_npc_context_carries_deeds_and_open_obligations_into_relationships(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        record_skaz_npc_encounter, record_skaz_npc_favor,
        create_skaz_npc_event, create_skaz_npc_promise,
        create_skaz_npc_debt, get_skaz_npc_relationships,
        get_skaz_npc_promises, get_skaz_npc_debts,
    )
    from npc_life import format_npc_context

    record_skaz_npc_encounter(1, "rem", "Рем", "Нижний край", "Познакомились", "day-1")
    record_skaz_npc_favor("rem", "helped", "Сказ починил ставню переплётной", "favor-1")
    event = create_skaz_npc_event(
        "rem", "Рем", 2, "request", "Просьба Рема",
        "Принести крепкую нить", "day-2"
    )
    promise = create_skaz_npc_promise(event["id"], "Принести крепкую нить", "promise-1")
    debt = create_skaz_npc_debt("rem", "npc", "вернуть одолженную книгу", "debt-1")

    context = format_npc_context({
        "relationships": get_skaz_npc_relationships(),
        "promises": get_skaz_npc_promises("open"),
        "debts": get_skaz_npc_debts("open"),
        "initiatives": [],
        "meetings": [],
        "meeting_outcomes": [],
        "daily_routines": [],
    })

    assert "Сказ починил ставню переплётной" in context
    assert "Незакрытое обещание Сказа" in context
    assert promise["promise_text"] in context
    assert "этот человек должен Сказу" in context
    assert debt["description"] in context
    assert "Не выдумывать возврат" in context


def test_life_choices_are_rare_persistent_and_change_future_project_priority(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        get_pending_skaz_life_choice, get_skaz_life_focus,
        resolve_skaz_life_choice,
    )
    from skaz_projects import (
        ensure_skaz_projects, maybe_create_skaz_life_choice,
        format_projects_context, advance_skaz_projects,
    )

    ensure_skaz_projects(0, "start")
    assert maybe_create_skaz_life_choice(6, {}, {"location": "Кагалот"}, "day-6") is None
    choice = maybe_create_skaz_life_choice(7, {}, {"location": "Кагалот"}, "day-7")
    assert choice and choice["status"] == "pending"
    assert len(choice["options"]) == 2
    assert maybe_create_skaz_life_choice(8, {}, {"location": "Кагалот"}, "day-8")["id"] == choice["id"]

    context = format_projects_context()
    assert choice["prompt"] in context
    assert f"/choose {choice['id']} 1" in context

    selected = resolve_skaz_life_choice(choice["id"], "2", "chosen-at")
    assert selected and selected["status"] == "chosen"
    assert selected["selected_option"]["key"] == "2"
    assert get_skaz_life_focus() == selected["selected_option"]["focus_project"]
    assert get_pending_skaz_life_choice() is None
    assert resolve_skaz_life_choice(choice["id"], "1", "replay") is None

    # A chosen direction gets a strong, but not absolute, priority in later days.
    monkeypatch.setattr("skaz_projects._pick", lambda day, label, size: 0)
    progress = advance_skaz_projects(
        9, {"kind": "ordinary"}, {"location": "Соляной ряд"}, "day-9"
    )
    assert progress and progress[0]["project_slug"] == selected["selected_option"]["focus_project"]



def test_life_ledger_context_contains_only_saved_facts(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import save_skaz_life_ledger
    from living_world import format_life_ledger_context

    save_skaz_life_ledger(
        2,
        [{"kind": "daily", "summary": "Сказ провёл день у Соляного ряда"},
         {"kind": "meeting", "summary": "Обменялся новостями с Тирсой"}],
        "2026-12-04T10:00:00Z",
    )
    context = format_life_ledger_context(day_index=2)
    assert "День 3" in context
    assert "Сказ провёл день у Соляного ряда" in context
    assert "Обменялся новостями с Тирсой" in context
    assert "не добавляй" in context.lower()



def test_life_ledger_backfills_existing_adventures_and_encounters(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter
    from living_world import backfill_life_ledger, format_life_ledger_context

    event = daily_adventure(2)
    record_skaz_npc_encounter(
        2, "rem", "Рем", "Нижний край",
        "Обсудили старые переплёты", "2026-12-04T10:00:00Z"
    )
    backfill_life_ledger(2)
    context = format_life_ledger_context(day_index=2)
    assert event["summary"] in context
    assert "Рем" in context
    assert "Обсудили старые переплёты" in context

def test_completing_npc_request_records_one_deed_and_trust_but_reading_message_does_not(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        record_skaz_npc_encounter, create_skaz_npc_event,
        resolve_skaz_npc_event, get_skaz_npc_relationships, get_skaz_npc_deeds,
    )

    record_skaz_npc_encounter(
        1, "rem", "Рем", "Нижний край", "Познакомились", "day-1"
    )
    before = get_skaz_npc_relationships()[0]["trust"]
    request = create_skaz_npc_event(
        "rem", "Рем", 2, "request", "Просьба Рема",
        "Принести крепкую нить", "day-2"
    )
    assert resolve_skaz_npc_event(request["id"], created_at="day-3") is True
    assert resolve_skaz_npc_event(request["id"], created_at="replay") is False
    assert get_skaz_npc_relationships()[0]["trust"] == before + 1
    deeds = get_skaz_npc_deeds("rem")
    assert len(deeds) == 1
    assert deeds[0]["deed_type"] == "request_completed"
    assert "Принести крепкую нить" in deeds[0]["description"]
    assert deeds[0]["created_at"] == "day-3"

    note = create_skaz_npc_event(
        "rem", "Рем", 3, "message", "Записка Рема",
        "Он нашёл старую бумагу", "day-4"
    )
    trust_before_note = get_skaz_npc_relationships()[0]["trust"]
    assert resolve_skaz_npc_event(note["id"], created_at="day-5") is True
    assert get_skaz_npc_relationships()[0]["trust"] == trust_before_note
    assert len(get_skaz_npc_deeds("rem")) == 1


def test_npc_meeting_invitations_require_next_day_routine_compatibility(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    import npc_life
    from storage import (
        record_skaz_npc_encounter, record_skaz_npc_favor, get_skaz_npc_events,
    )

    # Make the resident trusted enough to offer a meeting.
    record_skaz_npc_encounter(0, "rem", "Рем", "Нижний край", "Познакомились", "day-0")
    record_skaz_npc_favor("rem", "helped", "Сказ помог с переплётом", "favor-1")
    record_skaz_npc_favor("rem", "helped", "Сказ принёс бумагу", "favor-2")

    def deterministic_pick(seed, label, size):
        if label == "encounter-chance":
            return 99  # no unrelated chance encounter
        if label == "initiative-chance":
            return 0   # force the initiative path
        return 0

    monkeypatch.setattr(npc_life, "_pick", deterministic_pick)

    # Find a day on which Rem's next-day routine is compatible with the
    # Salt Row, then verify the invitation is offered there.
    compatible_day = next(
        day for day in range(1, 80)
        if "Соляной ряд" in npc_life.ROUTINE_MEETING_AREAS.get(
            npc_life._routine_for_npc("rem", day + 1)["place"], set()
        )
    )
    compatible = npc_life.daily_npc_life({
        "day_index": compatible_day, "location": "Соляной ряд", "region": "Кагалот"
    })
    compatible_events = get_skaz_npc_events("pending", 10)
    assert compatible_events
    assert compatible_events[0]["event_type"] == "meeting"
    assert "Соляной ряд" in compatible_events[0]["body"]

    # A separate database avoids the first pending event suppressing a second
    # initiative. Rem's routine is still local, never at the distant river.
    monkeypatch.setattr(storage, "DB", tmp_path / "incompatible.db")
    storage.init_db()
    record_skaz_npc_encounter(0, "rem", "Рем", "Нижний край", "Познакомились", "day-0")
    record_skaz_npc_favor("rem", "helped", "Сказ помог с переплётом", "favor-1")
    record_skaz_npc_favor("rem", "helped", "Сказ принёс бумагу", "favor-2")
    incompatible_day = next(
        day for day in range(1, 80)
        if "Тихая Заводь" not in npc_life.ROUTINE_MEETING_AREAS.get(
            npc_life._routine_for_npc("rem", day + 1)["place"], set()
        )
    )
    npc_life.daily_npc_life({
        "day_index": incompatible_day, "location": "Тихая Заводь", "region": "Мерев"
    })
    incompatible_events = get_skaz_npc_events("pending", 10)
    assert incompatible_events
    assert incompatible_events[0]["event_type"] != "meeting"


def test_open_promise_gets_one_timed_followup_without_assuming_completion(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    import npc_life
    from storage import (
        record_skaz_npc_encounter, create_skaz_npc_event,
        create_skaz_npc_promise, get_skaz_npc_events,
    )
    record_skaz_npc_encounter(
        1, "rem", "Рем", "Нижний край", "Познакомились", "day-1"
    )
    request = create_skaz_npc_event(
        "rem", "Рем", 2, "request", "Просьба Рема",
        "Принести крепкую нить", "day-2"
    )
    promise = create_skaz_npc_promise(
        request["id"], "Принесу крепкую нить", "promise-day-2"
    )

    assert npc_life._promise_followup_options("rem", 6) == []
    options = npc_life._promise_followup_options("rem", 7)
    assert len(options) == 1
    assert options[0][0] == "message"
    assert "Принесу крепкую нить" in options[0][2]
    assert "исход обещания пока неизвестен" in options[0][2]

    # The reminder remains eligible if the exact fifth day had no initiative
    # slot; it should not be lost just because the world tick was delayed.
    delayed = npc_life._promise_followup_options("rem", 11)
    assert delayed == options

    # Persist the selected follow-up through the same event store used by
    # daily_npc_life; then ensure a resolved reminder cannot be offered again.
    event_type, title, body = options[0]
    from storage import create_skaz_npc_event, resolve_skaz_npc_event
    followup = create_skaz_npc_event(
        "rem", "Рем", 11, event_type, title, body, "followup-day-11"
    )
    assert followup["event_type"] == "message"
    assert resolve_skaz_npc_event(followup["id"])
    assert npc_life._promise_followup_options("rem", 12) == []
    assert promise["status"] == "open"


def test_completed_promise_and_debt_keep_their_actual_details_in_deeds(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        record_skaz_npc_encounter, create_skaz_npc_event,
        create_skaz_npc_promise, resolve_skaz_npc_promise,
        create_skaz_npc_debt, settle_skaz_npc_debt, get_skaz_npc_deeds,
    )
    record_skaz_npc_encounter(
        1, "rem", "Рем", "Нижний край", "Познакомились", "day-1"
    )
    request = create_skaz_npc_event(
        "rem", "Рем", 2, "request", "Просьба Рема",
        "Принести нить", "day-2"
    )
    promise = create_skaz_npc_promise(
        request["id"], "Принесу крепкую синюю нить", "promise"
    )
    assert resolve_skaz_npc_promise(promise["id"], "kept", "promise-done")
    debt = create_skaz_npc_debt(
        "rem", "npc", "вернуть одолженную книгу", "debt"
    )
    assert settle_skaz_npc_debt(debt["id"], "debt-paid")
    descriptions = [item["description"] for item in get_skaz_npc_deeds("rem", 10)]
    assert any("Принесу крепкую синюю нить" in item and "сдержал обещание" in item
               for item in descriptions)
    assert any("Рем вернул Сказу" in item and "вернуть одолженную книгу" in item
               for item in descriptions)


def test_npc_goal_completion_is_hidden_until_a_later_meeting(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter
    import npc_goals

    monkeypatch.setattr(npc_goals, "_roll", lambda npc_id, day, label, size=100: 99 if day == 3 else 0)
    record_skaz_npc_encounter(
        1, "rem", "Рем", "Нижний край", "Познакомились", "day-1"
    )

    # First progress step is learned at the next actual meeting.
    npc_goals.advance_npc_goals(2, {"kind": "ordinary"}, None, "day-2")
    npc_goals.advance_npc_goals(
        3, {"kind": "quiet"}, {"npc_id": "rem"}, "day-3"
    )
    known = npc_goals.get_known_npc_goals()
    assert known
    assert {row["status"] for row in known} == {"active"}
    assert max(row["progress"] for row in known) == 1

    # Rem completes the remaining steps independently, without meeting Skaz.
    for day in (4, 5, 6):
        npc_goals.advance_npc_goals(day, {"kind": "ordinary"}, None, f"day-{day}")

    with storage.connect() as db:
        actual = db.execute(
            "SELECT status,progress FROM skaz_npc_goals WHERE npc_id='rem'"
        ).fetchone()
    assert actual["status"] == "completed"
    assert actual["progress"] == 4

    # Skaz must still know only the first step until he meets Rem again.
    known = npc_goals.get_known_npc_goals()
    assert {row["status"] for row in known} == {"active"}
    assert max(row["progress"] for row in known) == 1
    assert all("собрать листы в единый переплёт" not in row["description"] for row in known)

    npc_goals.advance_npc_goals(
        7, {"kind": "quiet"}, {"npc_id": "rem"}, "day-7"
    )
    known = npc_goals.get_known_npc_goals()
    assert {row["status"] for row in known} == {"completed"}
    assert max(row["progress"] for row in known) == 4


def test_npc_encounter_scene_avoids_recent_repeats_deterministically(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import record_skaz_npc_encounter
    from npc_life import SCENES, _scene_for_npc

    repeated_scene = SCENES[0]
    for day in (1, 2, 3):
        record_skaz_npc_encounter(
            day, "rem", "Рем", "Нижний край", repeated_scene, f"day-{day}"
        )

    selected = _scene_for_npc("rem", 4)
    assert selected not in {repeated_scene}
    assert selected in SCENES
    assert _scene_for_npc("rem", 4) == selected




def test_npc_scene_options_respect_weather_location_and_trust():
    from npc_life import _scene_options_for_context

    shelter = "вместе переждали непогоду под одним навесом"
    friendly_help = "помогли друг другу с небольшим делом"
    friendly_chat = "встретились мельком; разговор вышел коротким, но доброжелательным"

    clear = _scene_options_for_context("Соляной ряд", "ясно", trust=0)
    rain = _scene_options_for_context("Соляной ряд", "сильный дождь", trust=0)
    strained = _scene_options_for_context("таверна «Пинта»", "ясно", trust=-3)
    trusted = _scene_options_for_context("таверна «Пинта»", "ясно", trust=4)

    assert shelter not in clear
    assert shelter in rain
    assert any("торгового шума" in scene for scene in clear)
    assert any("у стойки" in scene for scene in trusted)
    assert friendly_help not in strained
    assert friendly_chat not in strained
    assert friendly_help in trusted


def test_contextual_npc_scene_selection_is_deterministic(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from npc_life import _scene_for_npc

    args = ("rem", 21)
    context = {"location": "таверна «Пинта»", "weather": "ливень", "trust": 3}
    first = _scene_for_npc(*args, **context)
    second = _scene_for_npc(*args, **context)
    assert first == second
    from npc_life import _scene_options_for_context
    assert first in _scene_options_for_context(**context)

def test_stale_pending_npc_events_expire_but_recent_and_accepted_survive(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        create_skaz_npc_event, create_skaz_npc_meeting,
        get_skaz_npc_event,
    )
    from npc_life import daily_npc_life

    stale = create_skaz_npc_event(
        "rem", "Рем", 1, "message", "Старая записка", "Текст", "day-1"
    )
    recent = create_skaz_npc_event(
        "tirsa", "Тирса", 8, "message", "Свежая записка", "Текст", "day-8"
    )
    meeting_event = create_skaz_npc_event(
        "vel", "Вель", 2, "meeting", "Встреча", "Ждёт у складов", "day-2",
        location="склады Нижнего края",
    )
    meeting = create_skaz_npc_meeting(meeting_event["id"], "accepted")
    assert meeting and get_skaz_npc_event(meeting_event["id"])["status"] == "accepted"

    # The normal world tick performs expiry; seven full days are allowed.
    daily_npc_life({"day_index": 10, "location": "Соляной ряд"})

    assert get_skaz_npc_event(stale["id"])["status"] == "dismissed"
    assert get_skaz_npc_event(recent["id"])["status"] == "pending"
    assert get_skaz_npc_event(meeting_event["id"])["status"] == "accepted"


def test_npc_initiatives_have_distinct_character_voice(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from npc_life import _initiative_options

    signatures = {
        "rem": "не мни бумагу",
        "tirsa": "просто так её не раздают",
        "vel": "Следы — ещё не беда",
        "lior": "телега не бездонная",
        "ennek": "Река редко возвращает одно и то же",
    }
    for npc_id, signature in signatures.items():
        options = _initiative_options(npc_id, 5, "Соляной ряд")
        assert any(signature in body for _, _, body in options), npc_id


def test_npc_context_lists_each_open_obligation_only_once(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        record_skaz_npc_encounter, create_skaz_npc_event,
        create_skaz_npc_promise, create_skaz_npc_debt,
        get_skaz_npc_relationships, get_skaz_npc_promises, get_skaz_npc_debts,
    )
    from npc_life import format_npc_context

    record_skaz_npc_encounter(
        1, "rem", "Рем", "Нижний край", "Познакомились", "day-1"
    )
    request = create_skaz_npc_event(
        "rem", "Рем", 2, "request", "Просьба Рема",
        "Принести редкую синюю нить", "day-2"
    )
    promise = create_skaz_npc_promise(
        request["id"], "Принести редкую синюю нить до ярмарки", "promise-1"
    )
    debt = create_skaz_npc_debt(
        "rem", "npc", "вернуть книгу в синем переплёте", "debt-1"
    )
    context = format_npc_context({
        "relationships": get_skaz_npc_relationships(),
        "promises": get_skaz_npc_promises("open"),
        "debts": get_skaz_npc_debts("open", limit=20),
        "initiatives": [], "meetings": [], "meeting_outcomes": [],
        "daily_routines": [],
    })

    assert context.count(promise["promise_text"]) == 1
    assert context.count(debt["description"]) == 1
    assert context.count("Незакрытое обещание Сказа") == 1
    assert context.count("Незакрытый долг:") == 1


def test_scheduled_meeting_outcomes_are_goal_discovery_sources():
    from living_world import _npc_goal_encounters

    chance = {"npc_id": "rem", "scene": "поговорили"}
    outcomes = [
        {"npc_id": "tirsa", "status": "met"},
        {"npc_id": "vel", "status": "missed"},
    ]

    assert _npc_goal_encounters({
        "encounter": chance,
        "meeting_outcomes": outcomes,
    }) == [chance, outcomes[0]]
    assert _npc_goal_encounters({
        "encounter": None,
        "meeting_outcomes": [outcomes[1]],
    }) == []


def test_npc_goals_reveal_after_attended_meetings_but_not_missed_ones(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    import npc_goals
    from storage import record_skaz_npc_encounter

    monkeypatch.setattr(npc_goals, "_roll", lambda npc_id, day, label, size=100: 0)
    record_skaz_npc_encounter(
        1, "rem", "Рем", "Нижний край", "Познакомились", "day-1"
    )
    # Encounters are unique per world day, so seed the second relationship
    # on the preceding day rather than trying to create two chance encounters.
    record_skaz_npc_encounter(
        0, "tirsa", "Тирса", "Соляной ряд", "Познакомились", "day-0"
    )

    # Both residents make independent progress while Skaz is elsewhere.
    npc_goals.advance_npc_goals(2, {"kind": "ordinary"}, None, "day-2")
    npc_goals.advance_npc_goals(
        3, {"kind": "ordinary"},
        [{"npc_id": "rem", "status": "missed"}], "day-3"
    )
    assert npc_goals.get_known_npc_goals() == []

    # An attended scheduled meeting is as valid a source as a chance encounter.
    npc_goals.advance_npc_goals(
        4, {"kind": "ordinary"},
        [
            {"npc_id": "rem", "status": "met"},
            {"npc_id": "tirsa", "status": "met"},
        ],
        "day-4",
    )
    known = npc_goals.get_known_npc_goals()
    assert {row["npc_id"] for row in known} == {"rem", "tirsa"}
    assert all(row["status"] == "active" for row in known)
    assert all(row["progress"] == 3 for row in known)
    assert all(row["discovered_day"] == 4 for row in known)


def test_otherworld_artifacts_are_found_once_and_remain_mysterious(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from interworld_research import (
        advance_interworld_artifact, get_interworld_artifacts,
        format_interworld_context, INTERWORLD_ARTIFACTS,
    )
    snap = {"location": "Сухой Поворот", "region": "западные дороги"}
    first = advance_interworld_artifact(3, snap, {"summary": "После дождя Сказ заметил тёмный блеск."}, "day-3")
    assert first["id"] == "black_glass_slab"
    assert first["object"] == "плоская чёрная пластина неизвестного назначения"
    assert first["actual_found_at"] == "Сухой Поворот"
    assert first["advice_status"] == "awaiting_conversation"
    assert advance_interworld_artifact(3, snap, {}, "replay") is None
    assert len(get_interworld_artifacts()) == 1
    context = format_interworld_context()
    assert "Чёрная стеклянная дощечка" in context
    assert "происхождение не доказано" in context
    assert len({item["id"] for item in INTERWORLD_ARTIFACTS}) == len(INTERWORLD_ARTIFACTS)


def test_otherworld_artifact_schedule_adds_later_clues_in_order(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from interworld_research import advance_interworld_artifact, get_interworld_artifacts
    for day in (3, 11, 24, 43, 72):
        found = advance_interworld_artifact(day, {"location": "Почтовый дом Трёх Узлов"}, {}, f"day-{day}")
        assert found is not None
    artifacts = get_interworld_artifacts()
    assert [item["id"] for item in artifacts] == [
        "black_glass_slab", "single_earpiece", "plastic_card", "instant_photo", "metal_lighter"
    ]



def test_choices_and_npc_promises_append_durable_consequences_to_life_ledger(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        save_skaz_life_ledger, create_skaz_life_choice, resolve_skaz_life_choice,
        record_skaz_npc_encounter, create_skaz_npc_event, create_skaz_npc_promise,
        resolve_skaz_npc_promise, get_skaz_life_ledger,
    )
    save_skaz_life_ledger(4, [{"kind": "daily", "summary": "Обычный день Сказа."}], "day-4")

    choice = create_skaz_life_choice(
        4, "Чему уделить время?",
        [
            {"key": "1", "focus_project": "road_notebook", "label": "Составить атлас",
             "consequence": "Дорожный атлас стал главным занятием."},
            {"key": "2", "focus_project": "amulet_study", "label": "Изучать амулет",
             "consequence": "Изучение амулета стало главным занятием."},
        ],
        "day-4",
    )
    selected = resolve_skaz_life_choice(choice["id"], "1", "choice-time")
    assert selected["focus_project"] == "road_notebook"
    assert resolve_skaz_life_choice(choice["id"], "2", "duplicate") is None

    record_skaz_npc_encounter(4, "rem", "Рем", "Нижний край", "Познакомились", "day-4")
    event = create_skaz_npc_event(
        "rem", "Рем", 4, "request", "Просьба Рема", "Помочь с переплётом", "day-4"
    )
    promise = create_skaz_npc_promise(event["id"], "Принести крепкую нить", "promise-time")
    assert resolve_skaz_npc_promise(promise["id"], "kept", "promise-kept") is True
    assert resolve_skaz_npc_promise(promise["id"], "kept", "duplicate") is False

    ledger = get_skaz_life_ledger(day_index=4, limit=10)
    entries = ledger[-1]["entries"]
    assert any(item["kind"] == "life_choice" and "Дорожный атлас стал главным" in item["summary"] for item in entries)
    assert any(item["kind"] == "npc_promise_kept" and "Принести крепкую нить" in item["summary"] for item in entries)
    assert len([item for item in entries if item["kind"] == "life_choice"]) == 1
    assert len([item for item in entries if item["kind"] == "npc_promise_kept"]) == 1



def test_favors_and_debts_are_written_to_life_ledger_with_their_state_changes(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from storage import (
        save_skaz_life_ledger, record_skaz_npc_encounter, record_skaz_npc_favor,
        create_skaz_npc_debt, settle_skaz_npc_debt, get_skaz_life_ledger,
    )
    save_skaz_life_ledger(6, [{"kind": "daily", "summary": "День у мастерской."}], "day-6")
    record_skaz_npc_encounter(6, "rem", "Рем", "Нижний край", "Познакомились", "day-6")
    record_skaz_npc_favor("rem", "helped", "Починил переплёт", "favor-time")
    debt = create_skaz_npc_debt("rem", "skaz", "Вернуть одолженную книгу", "debt-time")
    assert settle_skaz_npc_debt(debt["id"], "debt-paid") is True
    assert settle_skaz_npc_debt(debt["id"], "duplicate") is False

    entries = get_skaz_life_ledger(day_index=6, limit=10)[-1]["entries"]
    assert any(item["kind"] == "npc_favor_helped" and "Починил переплёт" in item["summary"] for item in entries)
    assert any(item["kind"] == "npc_debt_opened" and "Вернуть одолженную книгу" in item["summary"] for item in entries)
    assert any(item["kind"] == "npc_debt_settled" and "вернул" in item["summary"] for item in entries)

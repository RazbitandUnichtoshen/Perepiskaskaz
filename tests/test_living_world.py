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

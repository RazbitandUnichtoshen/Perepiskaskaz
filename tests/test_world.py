import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage
import world


def test_world_calendar_advances_and_uses_known_season_names(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "world-calendar.db")
    storage.init_db()
    start = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
    first = world.world_snapshot(start)
    after_month = world.world_snapshot(start + timedelta(days=30))
    after_year = world.world_snapshot(start + timedelta(days=150))
    assert first["year"] == 1
    assert first["season"] == "Распев"
    assert first["day_of_season"] == 1
    assert after_month["season"] == "Недожарье"
    assert after_month["day_of_season"] == 1
    assert after_year["year"] == 2
    assert after_year["season"] == "Распев"


def test_world_weather_and_daily_event_are_stable_within_same_day(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "world-stability.db")
    storage.init_db()
    start = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
    a = world.world_snapshot(start)
    b = world.world_snapshot(start + timedelta(hours=5))
    assert a["weather"] == b["weather"]
    assert a["event"] == b["event"]
    assert a["resident"] == b["resident"]
    assert a["time"] != b["time"]


def test_world_anchor_survives_restart_and_is_global(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "world-persistence.db")
    storage.init_db()
    start = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
    first = world.world_snapshot(start)
    later = world.world_snapshot(start + timedelta(days=2))
    assert later["day_index"] == 2
    assert later["year"] == first["year"]
    # State is global, not scoped to a Telegram chat ID.
    state = storage.get_skaz_world_state()
    assert state["anchor_utc"] == start.isoformat()


def test_world_context_marks_weather_and_calendar_as_simulation(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "world-context.db")
    storage.init_db()
    snap = world.world_snapshot(datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc))
    context = world.format_world_context(snap)
    assert "не книжный канон" in context
    assert "не прогноз для реального города" in context
    assert "Соляной ряд" in context or snap["location"] in context

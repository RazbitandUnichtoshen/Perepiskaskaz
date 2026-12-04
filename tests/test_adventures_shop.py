import sys
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage
from adventures import daily_adventure
from shop import process_purchase, format_shop_context, is_shop_intent


def setup_db(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "skaz-life.db")
    storage.init_db()


def test_daily_adventure_is_persisted_and_never_rewritten(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    first = daily_adventure(12, datetime(2026, 12, 3, tzinfo=timezone.utc))
    second = daily_adventure(12, datetime(2026, 12, 4, tzinfo=timezone.utc))
    assert first == second
    assert first["day_index"] == 12
    assert "не книжный канон" in first["day_note"]


def test_different_days_have_independent_adventure_records(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    first = daily_adventure(20)
    second = daily_adventure(21)
    assert first["day_index"] == 20
    assert second["day_index"] == 21
    assert storage.get_skaz_adventure(20) == first
    assert storage.get_skaz_adventure(21) == second


def test_shop_purchase_updates_purse_and_inventory_once_per_request(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    assert is_shop_intent("Сказ, зайди в лавку Китана")
    purchase = process_purchase("Купи простую лампу")
    assert purchase["ok"] is True
    assert purchase["total"] == 5
    state = storage.get_skaz_shop_state()
    assert state["coins"] == 7
    assert state["inventory"]["simple_lamp"] == 1
    assert "Покупка совершена" in format_shop_context(purchase)


def test_shop_refuses_unknown_item_and_insufficient_funds(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    unknown = process_purchase("Купи драконий рог")
    assert unknown["unknown"] is True
    assert storage.get_skaz_shop_state()["coins"] == 12

    too_many = process_purchase("Купи 10 простых ламп")
    assert too_many["ok"] is False
    state = storage.get_skaz_shop_state()
    assert state["coins"] == 12
    assert state["inventory"] == {}


def test_shop_purchase_is_separate_from_group_memory(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    process_purchase("Купи масло")
    assert storage.get_group_memory(-1001)["events"] == []
    assert storage.get_skaz_diary(-1001) == []


def test_shop_visit_is_persistent_and_attendant_does_not_change(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from shop import record_shop_visit, format_shop_context
    snap = {"day_index": 3, "location": "Соляной ряд", "region": "Кагалот"}
    first = record_shop_visit(snap, datetime(2026, 12, 3, tzinfo=timezone.utc))
    second = record_shop_visit(snap, datetime(2026, 12, 4, tzinfo=timezone.utc))
    assert first == second
    assert first["attendant"] in {"Китан", "Заплатка", "никого"}
    assert first["scene"] in format_shop_context(visit=first)

def test_warm_memory_lamp_is_a_distinct_purchasable_bot_item(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    purchase = process_purchase("Купи лампу цвета тёплого воспоминания")
    assert purchase["ok"] is True
    assert purchase["item_id"] == "warm_memory_lamp"
    assert purchase["item_name"] == "лампа цвета тёплого воспоминания"
    assert purchase["total"] == 9
    state = storage.get_skaz_shop_state()
    assert state["coins"] == 3
    assert state["inventory"]["warm_memory_lamp"] == 1
    context = format_shop_context(purchase)
    assert "не показывает само воспоминание" in context



def test_daily_adventure_uses_location_specific_scene_and_is_deterministic(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    snapshot = {"location": "Тихая Заводь", "region": "дальние земли",
                "weather": "редкое ясное небо после долгой сырости"}
    from adventures import _pick, QUIET_CHANCE
    day = next(day for day in range(41, 100) if _pick(day, "quiet-or-active", 100) >= QUIET_CHANCE)
    first = daily_adventure(day, datetime(2026, 12, 3, tzinfo=timezone.utc), snapshot)
    second = daily_adventure(day, datetime(2026, 12, 4, tzinfo=timezone.utc),
                             {"location": "Соляной ряд", "weather": "мелкий колючий дождь"})
    assert first == second
    assert "пристани" in first["summary"].lower() or "лодк" in first["summary"].lower()
    assert "солн" in first["summary"].lower() or "сырости" in first["summary"].lower()


def test_daily_adventure_changes_scene_for_different_places(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from adventures import _place_scene

    port = _place_scene(7, {"location": "Тихая Заводь"})
    forest = _place_scene(7, {"location": "Лес колокольцев"})
    market = _place_scene(7, {"location": "Соляной ряд"})
    assert port and ("лод" in port["summary"].lower() or "пристан" in port["summary"].lower())
    assert forest and ("лес" in forest["summary"].lower() or "ствол" in forest["summary"].lower())
    assert market and "соляном ряду" in market["summary"].lower()


def test_daily_adventure_adds_only_grounded_weather_detail(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from adventures import _weather_note

    assert _weather_note(1, {"weather": "густой утренний туман"})
    assert "Туман" in _weather_note(1, {"weather": "густой утренний туман"})
    assert _weather_note(1, {"weather": "редкое ясное небо после долгой сырости"})
    assert _weather_note(1, {"weather": "необычно тихое, неподвижное небо"}) == ""
    from adventures import _place_scene
    assert _place_scene(1, {"location": "неизвестный переулок"}) is None


def test_every_world_location_has_a_matching_personal_scene(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    from adventures import _place_scene

    locations = (
        "чердак старого дома в Нижнем крае", "Соляной ряд", "улица Скорняков",
        "Квартал Охотников", "таверна «Пинта»", "Малая Скобяная",
        "Соляные ворота", "Серый тракт", "Долгий Брод", "Ветряные холмы",
        "Лес колокольцев", "старая почтовая дорога", "Мерев",
        "Тихая Заводь", "развалины Счётной башни",
    )
    for day, location in enumerate(locations, start=1):
        scene = _place_scene(day, {"location": location})
        assert scene is not None, location
        assert scene["kind"] == "local_scene"
        assert scene["summary"]

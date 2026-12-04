import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import storage
from canon_history import CANONICAL_CHARACTERS, extract_canon_stories_from_reply,format_canon_scene_opportunity,format_skaz_canon_history_context,get_skaz_canon_relationships,get_skaz_canon_stories,record_canon_stories_from_reply,record_skaz_canon_story

def setup_db(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB",tmp_path/"canon-history.db")
    storage.init_db()

def test_only_first_person_interactions_are_extracted():
    assert extract_canon_stories_from_reply("В первой книге Китан встретил Сквозника у знака.")==[]
    assert extract_canon_stories_from_reply("Китан и Скандик поговорили у дороги.")==[]
    assert extract_canon_stories_from_reply("Мне кажется, Китан поступил правильно.")==[]

def test_first_person_story_with_book_character_is_extracted():
    found=extract_canon_stories_from_reply("Вчера я встретил Китана у старой стены, и мы немного поговорили.")
    assert len(found)==1 and found[0]["character_id"]=="kitan"
    assert found[0]["event_type"]=="conversation"

def test_negated_and_hypothetical_interactions_are_not_memories():
    assert extract_canon_stories_from_reply("Я не встретил Китана и не поговорил с ним.") == []
    assert extract_canon_stories_from_reply("Я бы встретил Китана, если бы оказался у старой стены.") == []
    assert extract_canon_stories_from_reply("Может быть, я помогу Брену завтра.") == []

def test_canon_scene_opportunity_is_rare_anchored_and_not_an_event(tmp_path,monkeypatch):
    setup_db(tmp_path,monkeypatch)
    outside = {"day_index": 3, "location": "Серый тракт"}
    assert format_canon_scene_opportunity(outside) == ""
    found = [
        format_canon_scene_opportunity({"day_index": day, "location": "таверна «Пинта»"})
        for day in range(120)
    ]
    assert any("Хозяйка Пинты" in item or "Заплатка" in item for item in found)
    assert all("НЕ свершившийся факт" in item for item in found if item)
    assert format_canon_scene_opportunity({"day_index": 7, "location": "таверна «Пинта»"}) == format_canon_scene_opportunity({"day_index": 7, "location": "таверна «Пинта»"})

def test_canon_scene_opportunities_use_only_each_characters_confirmed_place(tmp_path,monkeypatch):
    setup_db(tmp_path,monkeypatch)
    places = {
        "Малая Скобяная": "Аня-Яна",
        "Квартал Охотников": "Брен",
    }
    for location, expected_name in places.items():
        opportunities = [
            format_canon_scene_opportunity({"day_index":day,"location":location})
            for day in range(150)
        ]
        assert any(expected_name in item for item in opportunities)
        assert all(not item or expected_name in item for item in opportunities)

def test_canon_scene_opportunity_respects_recent_character_history(tmp_path,monkeypatch):
    setup_db(tmp_path,monkeypatch)
    record_skaz_canon_story("pinta_hozka",5,"conversation","Разговор","Я поговорил с хозяйкой Пинты у стойки.","day-5")
    # The character's own cooldown is enforced; another anchored character may still qualify.
    for day in range(6,17):
        opportunity = format_canon_scene_opportunity({"day_index":day,"location":"таверна «Пинта»"})
        assert "Хозяйка Пинты" not in opportunity


def test_registry_contains_real_book_characters_not_artifacts_or_dead_people():
    assert "zaplatka" in CANONICAL_CHARACTERS
    assert "pinta_hozka" in CANONICAL_CHARACTERS
    assert "polslovo" not in CANONICAL_CHARACTERS
    assert "volk_porcheny" not in CANONICAL_CHARACTERS
    assert "garth" not in CANONICAL_CHARACTERS
    assert "ilven" not in CANONICAL_CHARACTERS
    assert "tomash" not in CANONICAL_CHARACTERS


def test_personal_story_is_saved_once_and_keeps_character_specific_history(tmp_path,monkeypatch):
    setup_db(tmp_path,monkeypatch)
    reply="Я встретил Китана у старой стены, и мы немного поговорили. Позже я помог Брену донести ящик до мастерской."
    first=record_canon_stories_from_reply(reply,12,"day-12")
    second=record_canon_stories_from_reply(reply,12,"day-12")
    assert len(first)==2 and len(second)==2 and len(get_skaz_canon_stories(day_index=12))==2
    rel={x["character_id"]:x for x in get_skaz_canon_relationships(12)}
    assert rel["kitan"]["events"]==1 and rel["bren"]["events"]==1
    assert "Китан" in format_skaz_canon_history_context(12) and "Брен" in format_skaz_canon_history_context(12)

def test_history_does_not_reveal_future_events(tmp_path,monkeypatch):
    setup_db(tmp_path,monkeypatch)
    record_skaz_canon_story("skandik",20,"help","Скандик: помощь","Я помог Скандику поднять телегу.","day-20")
    assert get_skaz_canon_stories(day_index=19)==[]
    assert "Скандик" not in format_skaz_canon_history_context(19)
    assert "Скандик" in format_skaz_canon_history_context(20)

def test_unknown_characters_and_invalid_events_are_rejected(tmp_path,monkeypatch):
    setup_db(tmp_path,monkeypatch)
    assert record_skaz_canon_story("invented_person",1,"meeting","Встреча","Я встретил незнакомца.","day-1") is None
    assert record_skaz_canon_story("kitan",1,"teleport","Встреча","Я встретил Китана.","day-1") is None
    assert get_skaz_canon_stories()==[]

def test_canon_history_is_global_not_keyed_by_chat_or_user(tmp_path,monkeypatch):
    setup_db(tmp_path,monkeypatch)
    record_canon_stories_from_reply("Я встретил Китана, и мы поговорили.",2,"day-2")
    with storage.connect() as db:
        cols={x["name"] for x in db.execute("PRAGMA table_info(skaz_canon_stories)")}
    assert "chat_id" not in cols and "user_id" not in cols

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import creative_context
import creative_life
import local_model
import storage


def setup_db(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "creative-life.db")
    storage.init_db()


def test_authored_neighbor_story_is_discovered_from_creative_folder():
    stories = creative_life.load_creative_life_stories()
    story = next(item for item in stories if item["story_id"] == "neighbor_in_the_rain")
    assert [scene["scene_id"] for scene in story["scenes"]] == [
        "first_meeting", "second_meeting", "third_meeting"
    ]
    assert len(story["scenes"][0]["choices"]) >= 4


def test_new_markdown_story_is_seen_without_module_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(creative_context, "CREATIVE_DIR", tmp_path)
    assert creative_context.refresh_creative_docs() == []
    (tmp_path / "new_story.md").write_text(
        "# Новая история\n\nЛевен и Сказ встретились под навесом.",
        encoding="utf-8",
    )
    result = creative_context.relevant_creative("Левен встретились под навесом")
    assert "new_story.md" in result


def test_life_context_offers_matching_scene_as_unlived_opportunity(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    context, offered = creative_life.build_creative_life_context(
        "Хочу поговорить о Левене и табурете"
    )
    assert offered == {("neighbor_in_the_rain", "first_meeting")}
    assert "ещё не прожита" in context
    assert "Пошутить о табурете" in context
    assert "не книжный канон" in context


def test_generic_daily_question_can_surface_active_branch_only(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = creative_life.load_creative_life_stories()[0]
    scene = story["scenes"][0]
    choice = scene["choices"][0]
    creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        10, "2026-12-09T00:00:00+00:00",
    )
    context, offered = creative_life.build_creative_life_context(
        "Как у тебя дела?", day_index=11, allow_new=True
    )
    assert offered == {("neighbor_in_the_rain", "second_meeting")}
    assert "second_meeting" in context
    assert "уже начатая ветка" in context


def test_active_story_waits_for_a_later_world_day(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "neighbor_in_the_rain"
    )
    scene = story["scenes"][0]
    choice = scene["choices"][0]
    creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        10, "2026-12-09T00:00:00+00:00",
    )
    same_day, same_day_offered = creative_life.build_creative_life_context(
        "Левен и ящик", day_index=10
    )
    next_day, next_day_offered = creative_life.build_creative_life_context(
        "Левен и ящик", day_index=11
    )
    assert same_day == ""
    assert same_day_offered == set()
    assert "second_meeting" in next_day
    assert next_day_offered == {("neighbor_in_the_rain", "second_meeting")}


def test_local_output_sanitizer_preserves_life_event_for_validation():
    marker = (
        '[[SKAZ_LIFE_EVENT {"story_id":"neighbor_in_the_rain",'
        '"scene_id":"first_meeting","choice_id":"joke_about_stool"}]]'
    )
    raw = "Сказ: /think\\nПошутил о <Date> табурете. [[SKAZ_SECRET hidden=true]] " + marker
    sanitized = local_model._sanitize_local_model_output(raw)
    answer, event = creative_life.extract_creative_life_event(
        sanitized, {("neighbor_in_the_rain", "first_meeting")}
    )
    assert answer == "Пошутил о табурете."
    assert event["choice"]["choice_id"] == "joke_about_stool"


def test_event_marker_is_removed_and_only_offered_valid_choice_is_accepted():
    marker = (
        '[[SKAZ_LIFE_EVENT {"story_id":"neighbor_in_the_rain",'
        '"scene_id":"first_meeting","choice_id":"joke_about_stool"}]]'
    )
    answer, event = creative_life.extract_creative_life_event(
        "Пошутил о табурете.\n" + marker, {("neighbor_in_the_rain", "first_meeting")}
    )
    assert answer == "Пошутил о табурете."
    assert event["choice"]["choice_id"] == "joke_about_stool"

    answer, event = creative_life.extract_creative_life_event(
        "Обычный ответ. " + marker, set()
    )
    assert answer == "Обычный ответ."
    assert event is None


def test_multiple_internal_markers_are_removed_but_never_committed():
    marker = (
        '[[SKAZ_LIFE_EVENT {"story_id":"neighbor_in_the_rain",'
        '"scene_id":"first_meeting","choice_id":"joke_about_stool"}]]'
    )
    answer, event = creative_life.extract_creative_life_event(
        "Ответ. " + marker + " " + marker,
        {("neighbor_in_the_rain", "first_meeting")},
    )
    assert answer == "Ответ."
    assert event is None


def test_invalid_scene_or_choice_never_becomes_a_lived_event():
    marker = (
        '[[SKAZ_LIFE_EVENT {"story_id":"neighbor_in_the_rain",'
        '"scene_id":"invented_scene","choice_id":"invented_choice"}]]'
    )
    answer, event = creative_life.extract_creative_life_event(
        "Я встретил кого-то. " + marker, {("neighbor_in_the_rain", "first_meeting")}
    )
    assert answer == "Я встретил кого-то."
    assert event is None


def test_lived_choice_updates_state_relationship_and_ledger_once(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "neighbor_in_the_rain"
    )
    scene = story["scenes"][0]
    choice = next(item for item in scene["choices"] if item["choice_id"] == "offer_help")
    event = {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]}

    first = creative_life.record_creative_life_event(
        event, 12, "2026-12-09T00:00:00+00:00"
    )
    second = creative_life.record_creative_life_event(
        event, 12, "2026-12-09T00:01:00+00:00"
    )

    assert first["created"] is True
    assert second["created"] is False
    states = storage.get_skaz_creative_story_states()
    assert states[0]["status"] == "active"
    assert states[0]["next_scene_id"] == "second_meeting"
    events = creative_life.creative_life_history("neighbor_in_the_rain")
    assert len(events) == 1
    assert events[0]["choice_id"] == "offer_help"

    relations = storage.get_skaz_npc_relationships()
    leven = next(item for item in relations if item["npc_id"] == "leven")
    assert leven["encounters"] == 1
    assert leven["trust"] == 1
    assert leven["bond"] == "знакомые"
    ledger = storage.get_skaz_life_ledger(day_index=12, limit=10)
    entries = [entry for row in ledger for entry in row["entries"]]
    assert sum(entry["kind"] == "creative_story" for entry in entries) == 1


def test_story_choice_can_damage_trust_without_friendship_by_encounter_count(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "neighbor_in_the_rain"
    )
    scene = story["scenes"][2]
    choice = next(item for item in scene["choices"] if item["choice_id"] == "distort_message")
    creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        30, "2026-12-09T00:00:00+00:00",
    )
    leven = next(
        item for item in storage.get_skaz_npc_relationships()
        if item["npc_id"] == "leven"
    )
    assert leven["trust"] == -3
    assert leven["bond"] == "напряжённые отношения"


def test_completed_story_is_not_offered_again(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "neighbor_in_the_rain"
    )
    scene = story["scenes"][2]
    choice = scene["choices"][0]
    creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        20, "2026-12-09T00:00:00+00:00",
    )
    context, offered = creative_life.build_creative_life_context("Левен, записка Тарну")
    assert context == ""
    assert offered == set()

def test_story_metadata_added_later_is_discovered_without_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(creative_context, "CREATIVE_DIR", tmp_path)
    block = """<!-- SKAZ_LIFE_STORY
{
  "schema_version": 1,
  "story_id": "newly_written_story",
  "title": "Новая история",
  "scenes": [
    {
      "scene_id": "opening",
      "trigger_keywords": ["фонарь"],
      "prompt": "Сказ заметил погасший фонарь.",
      "choices": [
        {"choice_id": "inspect", "label": "Осмотреть фонарь", "outcome": "Сказ осмотрел фонарь.", "next_scene_id": null}
      ]
    }
  ]
}
SKAZ_LIFE_STORY -->"""
    (tmp_path / "new_story.md").write_text("# Новая история\n\n" + block, encoding="utf-8")
    first = creative_life.load_creative_life_stories()
    assert [item["story_id"] for item in first] == ["newly_written_story"]
    (tmp_path / "another_story.md").write_text("# Ещё одна заметка", encoding="utf-8")
    refreshed = creative_life.load_creative_life_stories()
    assert [item["story_id"] for item in refreshed] == ["newly_written_story"]


def test_story_only_npc_does_not_break_daily_npc_simulation(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "neighbor_in_the_rain"
    )
    scene = story["scenes"][0]
    choice = next(item for item in scene["choices"] if item["choice_id"] == "offer_help")
    creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        12, "2026-12-09T00:00:00+00:00",
    )
    from npc_life import daily_npc_life
    result = daily_npc_life({"day_index": 13, "location": "Соляной ряд"})
    assert isinstance(result["relationships"], list)

def test_unstarted_story_does_not_interrupt_ordinary_small_talk(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    context, offered = creative_life.build_creative_life_context("Как дела?")
    assert context == ""
    assert offered == set()

def test_cross_npc_scene_applies_different_relationship_effects_atomically(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = {
        "story_id": "shared_key_chain",
        "location": "доска объявлений",
        "participants": [
            {"id": "kel", "name": "Кел"},
            {"id": "vesta", "name": "Веста"},
            {"id": "rada", "name": "Рада"},
        ],
    }
    scene = {
        "scene_id": "key_on_board",
        "participants": ["kel", "vesta", "rada"],
    }
    choice = {
        "choice_id": "ask_before_taking",
        "outcome": "Сказ спросил разрешения и не стал забирать ключ без согласия.",
        "relationship_effects": {
            "kel": {"trust_delta": 1},
            "vesta": {"trust_delta": 2},
            "rada": {"trust_delta": 0},
        },
        "next_scene_id": "three_theories",
    }
    result = creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        40, "2026-12-09T00:00:00+00:00",
    )
    assert result["created"] is True
    relations = {item["npc_id"]: item for item in storage.get_skaz_npc_relationships()}
    assert relations["kel"]["trust"] == 1
    assert relations["vesta"]["trust"] == 2
    assert relations["rada"]["trust"] == 0
    assert all(relations[npc]["encounters"] == 1 for npc in ("kel", "vesta", "rada"))
    for npc_id in ("kel", "vesta", "rada"):
        history = storage.get_skaz_npc_history(npc_id)
        assert len(history) == 1
        assert history[0]["source"] == "creative_story"

def test_autonomous_initiative_can_offer_a_new_scene_without_user_keyword(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    context, offered = creative_life.build_creative_life_context(
        "Как дела?", day_index=5, allow_new=True
    )
    assert len(offered) == 1
    assert "ВОЗМОЖНОЕ ПРОДОЛЖЕНИЕ" in context
    assert "ещё не прожита" in context

def test_key_chain_from_creative_folder_runs_as_multi_npc_story(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "key_that_changed_hands"
    )
    context, offered = creative_life.build_creative_life_context(
        "На доске объявлений висит старый ключ", day_index=50
    )
    assert offered == {("key_that_changed_hands", "key_on_board")}
    assert "Кел" in context and "Веста" in context and "Рада" in context

    scene = next(item for item in story["scenes"] if item["scene_id"] == "key_on_board")
    choice = next(item for item in scene["choices"] if item["choice_id"] == "ask_who_left_key")
    marker = (
        '[[SKAZ_LIFE_EVENT {"story_id":"key_that_changed_hands",'
        '"scene_id":"key_on_board","choice_id":"ask_who_left_key"}]]'
    )
    answer, event = creative_life.extract_creative_life_event(
        "Я спросил, кто оставил ключ. " + marker,
        offered,
    )
    assert answer == "Я спросил, кто оставил ключ."
    assert event["choice"]["choice_id"] == "ask_who_left_key"
    # The validated branch is committed by the same runtime function used after delivery.
    result = creative_life.record_creative_life_event(
        event, 50, "2026-12-09T00:00:00+00:00",
    )
    assert result["created"] is True
    relations = {item["npc_id"]: item for item in storage.get_skaz_npc_relationships()}
    assert relations["kel"]["trust"] == 1
    assert relations["vesta"]["trust"] == 1
    assert relations["rada"]["trust"] == 1
    assert all(
        storage.get_skaz_npc_history(npc_id)[0]["source"] == "creative_story"
        for npc_id in ("kel", "vesta", "rada")
    )
    from npc_life import daily_npc_life
    daily = daily_npc_life({"day_index": 51, "location": "Соляной ряд"})
    assert isinstance(daily["relationships"], list)

def test_runtime_metadata_is_not_dumped_into_literary_prompt_context():
    from creative_context import relevant_creative
    context = relevant_creative("Левен дождь табурет мастерская")
    assert "SKAZ_LIFE_STORY" not in context
    assert "relationship_effect" not in context
    assert "Левен" in context

def test_unstarted_story_cannot_jump_to_a_later_scene_by_keyword(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    context, offered = creative_life.build_creative_life_context(
        "В общей кладовой лежат образцы красок", day_index=60
    )
    assert context == ""
    assert offered == set()

def test_autonomous_new_story_opportunities_rotate_by_world_day(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    _, day_five = creative_life.build_creative_life_context(
        "Как дела?", day_index=5, allow_new=True
    )
    _, day_six = creative_life.build_creative_life_context(
        "Как дела?", day_index=6, allow_new=True
    )
    assert len(day_five) == 1 and len(day_six) == 1
    assert day_five != day_six

def test_walking_away_without_contact_does_not_create_false_acquaintance(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "neighbor_in_the_rain"
    )
    scene = story["scenes"][0]
    choice = next(item for item in scene["choices"] if item["choice_id"] == "wait_quietly")
    result = creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        70, "2026-12-09T00:00:00+00:00",
    )
    assert result["created"] is True
    assert storage.get_skaz_npc_relationships() == []
    assert storage.get_skaz_creative_story_states()[0]["status"] == "completed"


def _start_olven_record_branch(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "key_that_changed_hands"
    )
    scene = next(item for item in story["scenes"] if item["scene_id"] == "three_theories")
    choice = next(item for item in scene["choices"] if item["choice_id"] == "ask_olven_for_records")
    creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        10, "2026-12-09T12:00:00+00:00",
    )
    return story


def test_offscreen_npc_event_advances_after_authored_delay_without_becoming_skaz_memory(tmp_path, monkeypatch):
    _start_olven_record_branch(tmp_path, monkeypatch)
    assert creative_life.advance_creative_life_offscreen(
        10, "2026-12-09T12:00:00+00:00"
    ) == []
    advanced = creative_life.advance_creative_life_offscreen(
        11, "2026-12-10T12:00:00+00:00"
    )
    assert len(advanced) == 1
    assert advanced[0]["event_id"] == "olven_finds_smudged_register_note"
    assert advanced[0]["day_index"] == 11
    world_events = storage.get_skaz_creative_world_events(
        story_id="key_that_changed_hands", include_heard=True
    )
    assert len(world_events) == 1
    assert world_events[0]["heard_day"] is None
    personal_rows = storage.get_skaz_life_ledger(day_index=11, limit=20)
    assert not any(
        entry["kind"] == "heard_offscreen_story"
        for row in personal_rows for entry in row["entries"]
    )


def test_offscreen_event_is_only_offered_for_its_authored_reveal_scene(tmp_path, monkeypatch):
    _start_olven_record_branch(tmp_path, monkeypatch)
    creative_life.advance_creative_life_offscreen(11, "2026-12-10T12:00:00+00:00")
    unrelated, unrelated_offered = creative_life.build_creative_life_context(
        "Поговорим о погоде", day_index=12
    )
    assert unrelated == ""
    assert unrelated_offered == set()
    context, offered = creative_life.build_creative_life_context(
        "Мартен и старые записи", day_index=12
    )
    event_ids = creative_life.offered_offscreen_event_ids_for_scenes(offered)
    assert ("key_that_changed_hands", "marten_confession") in offered
    assert ("key_that_changed_hands", "olven_finds_smudged_register_note") in event_ids
    assert "Олвен" in context


def test_skaz_can_learn_offscreen_event_only_through_offered_scene_marker(tmp_path, monkeypatch):
    _start_olven_record_branch(tmp_path, monkeypatch)
    creative_life.advance_creative_life_offscreen(11, "2026-12-10T12:00:00+00:00")
    context, offered = creative_life.build_creative_life_context(
        "Мартен и старые записи", day_index=12
    )
    event_ids = creative_life.offered_offscreen_event_ids_for_scenes(offered)
    assert ("key_that_changed_hands", "marten_confession") in offered
    assert ("key_that_changed_hands", "olven_finds_smudged_register_note") in event_ids
    assert "Олвен" in context
    marker = (
        '[[SKAZ_LIFE_EVENT {"story_id":"key_that_changed_hands",'
        '"scene_id":"marten_confession","choice_id":"let_marten_explain",'
        '"heard_offscreen_event_ids":["olven_finds_smudged_register_note"]}]]'
    )
    answer, event = creative_life.extract_creative_life_event(
        "Олвен показал мне выцветшую пометку, но сам не стал делать вывод.\\n" + marker,
        offered, event_ids,
    )
    assert "SKAZ_LIFE_EVENT" not in answer
    assert event["heard_offscreen_event_ids"] == ["olven_finds_smudged_register_note"]
    saved = creative_life.record_creative_life_event(
        event, 12, "2026-12-11T12:00:00+00:00"
    )
    assert saved and saved["created"]
    world_events = storage.get_skaz_creative_world_events(
        story_id="key_that_changed_hands", include_heard=True
    )
    assert world_events[0]["heard_day"] == 12
    ledger = storage.get_skaz_life_ledger(day_index=12, limit=20)
    heard = [
        entry for row in ledger for entry in row["entries"]
        if entry["kind"] == "heard_offscreen_story"
    ]
    assert len(heard) == 1
    assert "Олвен" in heard[0]["summary"]


def test_model_cannot_claim_unoffered_offscreen_event_as_heard():
    marker = (
        '[[SKAZ_LIFE_EVENT {"story_id":"key_that_changed_hands",'
        '"scene_id":"marten_confession","choice_id":"let_marten_explain",'
        '"heard_offscreen_event_ids":["olven_finds_smudged_register_note"]}]]'
    )
    _, event = creative_life.extract_creative_life_event(
        "Ответ. " + marker,
        {("key_that_changed_hands", "marten_confession")},
        set(),
    )
    assert event is not None
    assert event["heard_offscreen_event_ids"] == []


def test_active_story_allows_skaz_to_request_advice_without_committing_a_choice(tmp_path, monkeypatch):
    _start_olven_record_branch(tmp_path, monkeypatch)
    context, offered = creative_life.build_creative_life_context(
        "Мартен и старые записи", day_index=12
    )
    assert ("key_that_changed_hands", "marten_confession") in offered
    assert "попросить собеседника о совете" in context
    assert "после ответа взвесь совет и реши сам" in context
    answer, event = creative_life.extract_creative_life_event(
        "Я не уверен, стоит ли торопить Мартена. Как бы ты поступил?",
        offered,
    )
    assert event is None
    assert "Как бы ты поступил?" in answer


def test_offscreen_daily_tick_is_safe_before_any_story_has_been_played(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    assert creative_life.advance_creative_life_offscreen(
        1, "2026-12-09T08:00:00+00:00"
    ) == []
    assert storage.get_skaz_creative_story_states() == []
    assert storage.get_skaz_creative_story_events(limit=10) == []


def test_new_creative_companions_are_loadable_without_merging_same_named_npcs():
    stories = {item["story_id"]: item for item in creative_life.load_creative_life_stories()}
    expected = {
        "signs_remember_color",
        "step_always_late",
        "game_without_rules",
        "shared_cart_everyone",
        "rooftop_table",
        "letters_that_went_nowhere",
        "boat_no_one_left",
        "road_without_spare_wheel",
        "path_not_on_signpost",
        "hour_without_noise",
    }
    assert expected <= set(stories)
    for story_id in expected:
        story = stories[story_id]
        assert story["scenes"]
        participant_ids = [item["id"] for item in story["participants"]]
        assert len(participant_ids) == len(set(participant_ids)), story_id
        scene_ids = {scene["scene_id"] for scene in story["scenes"]}
        assert all(
            not choice.get("next_scene_id") or choice["next_scene_id"] in scene_ids
            for scene in story["scenes"] for choice in scene["choices"]
        ), story_id


def test_city_news_question_does_not_interrupt_active_personal_story(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    story = next(
        item for item in creative_life.load_creative_life_stories()
        if item["story_id"] == "neighbor_in_the_rain"
    )
    scene = story["scenes"][0]
    choice = scene["choices"][0]
    creative_life.record_creative_life_event(
        {"story": story, "scene": scene, "choice": choice, "summary": choice["outcome"]},
        10, "2026-12-09T00:00:00+00:00",
    )
    for message in ("Чем занимаешься?", "Что нового в Кагалоте?"):
        context, offered = creative_life.build_creative_life_context(message, day_index=11)
        assert context == ""
        assert offered == set()


def test_explicit_ordinary_reply_request_suppresses_matching_story_scene(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    context, offered = creative_life.build_creative_life_context(
        "Левен под дождём, но без истории — просто ответь на вопрос.", day_index=11
    )
    assert context == ""
    assert offered == set()


def test_each_new_story_companion_can_be_offered_and_persist_a_valid_choice(tmp_path, monkeypatch):
    setup_db(tmp_path, monkeypatch)
    queries = {
        "signs_remember_color": "вывески",
        "step_always_late": "уроки танца",
        "game_without_rules": "игра без правил",
        "shared_cart_everyone": "общая тележка",
        "rooftop_table": "стол на крыше",
        "letters_that_went_nowhere": "вернувшиеся письма",
        "boat_no_one_left": "лодка у настила",
        "road_without_spare_wheel": "запасное колесо",
        "path_not_on_signpost": "тропа на карте Ирены",
        "hour_without_noise": "тишина после полудня",
    }
    stories = {item["story_id"]: item for item in creative_life.load_creative_life_stories()}
    for index, (story_id, query) in enumerate(queries.items(), start=1):
        context, offered = creative_life.build_creative_life_context(query, day_index=100 + index)
        story = stories[story_id]
        scene = story["scenes"][0]
        assert (story_id, scene["scene_id"]) in offered, story_id
        choice = scene["choices"][0]
        marker = "[[SKAZ_LIFE_EVENT " + json.dumps({
            "story_id": story_id,
            "scene_id": scene["scene_id"],
            "choice_id": choice["choice_id"],
        }, ensure_ascii=False) + "]]"
        cleaned, event = creative_life.extract_creative_life_event(
            "Сказ совершил выбранное действие.\\n" + marker, offered
        )
        assert event is not None, story_id
        saved = creative_life.record_creative_life_event(
            event, 100 + index, f"2026-12-09T00:{index:02d}:00+00:00"
        )
        assert saved and saved.get("created"), story_id

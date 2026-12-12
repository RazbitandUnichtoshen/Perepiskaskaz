import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from telegram_game.content import get_campaign, load_campaigns
from telegram_game.engine import (
    GameActionError,
    apply_choice,
    available_choices,
    resolve_free_text,
)
from telegram_game.models import GameSession

CAMPAIGN_ID = "weight_without_direction"


def _campaign():
    return replace(get_campaign(CAMPAIGN_ID, include_disabled=True), enabled=True)


def _play(campaign, choices):
    session = GameSession.new(1, campaign)
    for choice_id in choices:
        session = apply_choice(campaign, session, choice_id).session
    return session


def _ids(campaign, session):
    scene = campaign.scenes[session.scene_id]
    return {choice.choice_id for choice in available_choices(scene, session.state)}


TO_ENTRY = ["help_observe", "hang_plumb", "check_light", "go_entry"]


def test_campaign_is_valid_but_not_published():
    campaign = get_campaign(CAMPAIGN_ID, include_disabled=True)

    assert campaign is not None
    assert campaign.enabled is False
    assert campaign.start_scene_id == "stones_site"
    assert get_campaign(CAMPAIGN_ID) is None
    assert all(item.campaign_id != CAMPAIGN_ID for item in load_campaigns())


def test_callbacks_fit_telegram_limit_and_every_scene_is_reachable():
    campaign = _campaign()
    for scene in campaign.scenes.values():
        for choice in scene.choices:
            assert len(f"tg_game:9999:{scene.scene_id}:{choice.choice_id}".encode("utf-8")) <= 64
            assert not choice.choice_id.startswith("m_")

    reached, queue = set(), [campaign.start_scene_id]
    while queue:
        scene_id = queue.pop()
        if scene_id in reached:
            continue
        reached.add(scene_id)
        queue.extend(c.next_scene_id for c in campaign.scenes[scene_id].choices if c.next_scene_id)
    assert reached == set(campaign.scenes)


def test_every_non_terminal_scene_always_has_a_way_forward():
    for scene in _campaign().scenes.values():
        if not scene.terminal:
            assert any(not choice.requires for choice in scene.choices), scene.scene_id


def test_aliases_are_unambiguous_within_each_scene():
    for scene in _campaign().scenes.values():
        seen = {}
        for choice in scene.choices:
            for alias in choice.aliases:
                assert alias not in seen, (scene.scene_id, alias)
                seen[alias] = choice.choice_id


def test_light_check_and_helper_stay_closed_until_the_plumb_is_hung():
    campaign = _campaign()
    session = _play(campaign, ["help_observe"])

    assert {"check_light", "ask_helper", "go_entry"}.isdisjoint(_ids(campaign, session))
    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "check_light")

    session = apply_choice(campaign, session, "hang_plumb").session
    assert {"check_light", "ask_helper"} <= _ids(campaign, session)
    assert "go_entry" not in _ids(campaign, session)


def test_the_entry_needs_both_the_plumb_and_the_light_check():
    campaign = _campaign()
    session = _play(campaign, ["help_observe", "hang_plumb", "check_light"])

    assert "go_entry" in _ids(campaign, session)


def test_an_observation_cannot_be_repeated():
    campaign = _campaign()
    session = _play(campaign, ["help_observe", "feel_stones"])

    assert "feel_stones" not in _ids(campaign, session)
    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "feel_stones")


def test_careful_entry_is_reachable_and_stays_an_inference():
    campaign = _campaign()
    session = _play(campaign, TO_ENTRY + ["write_careful"])

    assert session.status == "completed"
    assert session.scene_id == "ending_careful"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "completed"
    rows = {row["knowledge_id"]: row for row in session.state["knowledge"]}
    assert rows["perception_factors"]["status"] == "inference"
    assert not any(row["status"] == "verified" for row in rows.values())


def test_the_masons_story_stays_a_rumor_even_after_a_careful_entry():
    campaign = _campaign()
    steps = ["help_observe", "ask_collector", "hang_plumb", "check_light", "go_entry", "write_careful"]
    session = _play(campaign, steps)
    rows = {row["knowledge_id"]: row for row in session.state["knowledge"]}

    assert rows["mason_story"]["status"] == "rumor"


def test_open_entry_keeps_the_search_for_a_second_observer_open():
    campaign = _campaign()
    session = _play(campaign, TO_ENTRY + ["write_open"])

    assert session.scene_id == "ending_open"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "completed"
    threads = {item["thread_id"]: item["status"] for item in session.state["threads"]}
    assert threads["find_second_observer"] == "open"
    assert threads[CAMPAIGN_ID] == "closed"


def test_writing_the_story_as_proof_is_allowed_but_counts_as_failure():
    campaign = _campaign()
    session = _play(campaign, TO_ENTRY + ["write_proof"])

    assert session.scene_id == "ending_proof"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "failed"
    assert session.state["flags"]["proof_written"] is True


def test_declining_early_ends_quietly_without_knowledge():
    session = _play(_campaign(), ["decline_quietly"])

    assert session.status == "completed"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "abandoned"
    assert session.state["knowledge"] == []


def test_leaving_the_site_ends_the_story_without_a_verdict():
    session = _play(_campaign(), ["help_observe", "feel_stones", "leave_site"])

    assert session.scene_id == "ending_left"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "abandoned"


def test_free_text_matches_only_authored_aliases():
    campaign = _campaign()
    session = _play(campaign, ["help_observe"])
    scene = campaign.scenes["site"]

    assert resolve_free_text(scene, "Отвес!", session.state) == ("matched", "hang_plumb")
    assert resolve_free_text(scene, "камень", session.state) == ("unmatched", None)

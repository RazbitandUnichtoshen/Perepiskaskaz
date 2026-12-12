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

CAMPAIGN_ID = "leaf_before_its_copy"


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


TO_NOTE = [
    "help_check", "look_leaf", "read_old_inv", "read_new_inv",
    "compare_inventories", "go_note",
]


def test_campaign_is_valid_but_not_published():
    campaign = get_campaign(CAMPAIGN_ID, include_disabled=True)

    assert campaign is not None
    assert campaign.enabled is False
    assert campaign.start_scene_id == "records_room"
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


def test_inventories_cannot_be_compared_until_both_are_read():
    campaign = _campaign()
    session = _play(campaign, ["help_check", "read_old_inv"])

    assert "compare_inventories" not in _ids(campaign, session)
    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "compare_inventories")

    session = apply_choice(campaign, session, "read_new_inv").session
    assert "compare_inventories" in _ids(campaign, session)


def test_a_read_source_cannot_be_read_twice():
    campaign = _campaign()
    session = _play(campaign, ["help_check", "look_leaf"])

    assert "look_leaf" not in _ids(campaign, session)
    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "look_leaf")


def test_careful_note_is_locked_without_the_leaf_observation():
    campaign = _campaign()
    session = _play(campaign, [c for c in TO_NOTE if c != "look_leaf"])
    ids = _ids(campaign, session)

    assert session.scene_id == "note"
    assert "write_careful" not in ids
    assert {"write_open", "write_legend"} <= ids


def test_careful_note_is_reachable_and_stays_an_inference():
    campaign = _campaign()
    session = _play(campaign, TO_NOTE + ["write_careful"])

    assert session.status == "completed"
    assert session.scene_id == "ending_careful"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "completed"
    rows = {row["knowledge_id"]: row for row in session.state["knowledge"]}
    assert rows["order_ambiguous"]["status"] == "inference"
    assert not any(row["status"] == "verified" for row in rows.values())


def test_the_age_claim_stays_a_rumor_even_after_a_careful_note():
    campaign = _campaign()
    steps = ["help_check", "ask_age"] + TO_NOTE[1:] + ["write_careful"]
    session = _play(campaign, steps)
    rows = {row["knowledge_id"]: row for row in session.state["knowledge"]}

    assert rows["thousand_years"]["status"] == "rumor"


def test_open_note_keeps_the_search_for_the_first_record_open():
    campaign = _campaign()
    session = _play(campaign, TO_NOTE + ["write_open"])

    assert session.scene_id == "ending_open"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "completed"
    threads = {item["thread_id"]: item["status"] for item in session.state["threads"]}
    assert threads["find_first_record"] == "open"
    assert threads[CAMPAIGN_ID] == "closed"


def test_writing_the_legend_is_allowed_but_counts_as_failure():
    campaign = _campaign()
    session = _play(campaign, TO_NOTE + ["write_legend"])

    assert session.scene_id == "ending_legend"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "failed"
    assert session.state["flags"]["legend_written"] is True


def test_declining_early_ends_quietly_without_new_knowledge():
    session = _play(_campaign(), ["decline_quietly"])

    assert session.status == "completed"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "abandoned"
    assert [row["knowledge_id"] for row in session.state["knowledge"]] == ["inventories_disagree"]


def test_leaving_the_box_ends_the_story_without_a_verdict():
    session = _play(_campaign(), ["help_check", "look_leaf", "leave_box"])

    assert session.scene_id == "ending_left"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "abandoned"


def test_free_text_matches_only_authored_aliases():
    campaign = _campaign()
    session = _play(campaign, ["help_check"])
    scene = campaign.scenes["box"]

    assert resolve_free_text(scene, "Лист!", session.state) == ("matched", "look_leaf")
    assert resolve_free_text(scene, "опись", session.state) == ("unmatched", None)

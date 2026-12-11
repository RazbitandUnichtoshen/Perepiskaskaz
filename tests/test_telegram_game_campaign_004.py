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

CAMPAIGN_ID = "copy_without_a_date"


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


TO_CARD = [
    "help_compare", "look_sheet_a", "look_sheet_b", "ask_when_copied",
    "read_inventory", "compare_sheets", "go_card",
]


def test_campaign_is_valid_but_not_published():
    campaign = get_campaign(CAMPAIGN_ID, include_disabled=True)

    assert campaign is not None
    assert campaign.enabled is False
    assert campaign.start_scene_id == "archive_room"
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


def test_inventory_and_comparison_stay_closed_until_their_sources_are_seen():
    campaign = _campaign()
    session = _play(campaign, ["help_compare"])

    assert {"read_inventory", "compare_sheets"}.isdisjoint(_ids(campaign, session))
    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "read_inventory")

    session = apply_choice(campaign, session, "look_sheet_a").session
    assert "compare_sheets" not in _ids(campaign, session)
    session = apply_choice(campaign, session, "look_sheet_b").session
    assert {"read_inventory", "compare_sheets"} <= _ids(campaign, session)


def test_a_viewed_sheet_cannot_be_viewed_twice():
    campaign = _campaign()
    session = _play(campaign, ["help_compare", "look_sheet_a"])

    assert "look_sheet_a" not in _ids(campaign, session)
    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "look_sheet_a")


def test_balanced_card_is_reachable_and_stays_an_inference():
    campaign = _campaign()
    session = _play(campaign, TO_CARD + ["write_balanced"])

    assert session.status == "completed"
    assert session.scene_id == "ending_balanced"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "completed"
    rows = {row["knowledge_id"]: row for row in session.state["knowledge"]}
    assert rows["stage_difference"]["status"] == "inference"
    assert not any(row["status"] == "verified" for row in rows.values())


def test_balanced_card_is_locked_without_the_late_inventory():
    campaign = _campaign()
    steps = [c for c in TO_CARD if c != "read_inventory"]
    session = _play(campaign, steps)
    ids = _ids(campaign, session)

    assert "write_balanced" not in ids
    assert {"write_open", "write_accusation"} <= ids


def test_open_card_keeps_the_search_for_the_original_open():
    campaign = _campaign()
    session = _play(campaign, TO_CARD + ["write_open"])

    assert session.scene_id == "ending_open"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "completed"
    threads = {item["thread_id"]: item["status"] for item in session.state["threads"]}
    assert threads["find_original_ledger"] == "open"
    assert threads[CAMPAIGN_ID] == "closed"


def test_accusation_is_allowed_but_counts_as_failure():
    campaign = _campaign()
    session = _play(campaign, TO_CARD + ["write_accusation"])

    assert session.scene_id == "ending_accusation"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "failed"
    assert session.state["flags"]["accusation_written"] is True


def test_declining_early_ends_quietly_without_knowledge():
    session = _play(_campaign(), ["decline_quietly"])

    assert session.status == "completed"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "abandoned"
    assert [row["knowledge_id"] for row in session.state["knowledge"]] == ["two_copies_differ"]


def test_leaving_the_table_ends_the_story_without_a_verdict():
    session = _play(_campaign(), ["help_compare", "look_sheet_a", "leave_table"])

    assert session.scene_id == "ending_left"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "abandoned"


def test_free_text_matches_only_authored_aliases():
    campaign = _campaign()
    session = _play(campaign, ["help_compare"])
    scene = campaign.scenes["table"]

    assert resolve_free_text(scene, "Лист А!", session.state) == ("matched", "look_sheet_a")
    assert resolve_free_text(scene, "опись", session.state) == ("unmatched", None)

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

CAMPAIGN_ID = "debt_of_support"


def _campaign():
    return replace(get_campaign(CAMPAIGN_ID, include_disabled=True), enabled=True)


def _play(campaign, choices):
    session = GameSession.new(1, campaign)
    for choice_id in choices:
        session = apply_choice(campaign, session, choice_id).session
    return session


BALANCED = [
    "hear_case", "agree_help",
    "go_workshop", "ask_carpenter", "ask_cabinet", "look_behind_cabinet", "invite_builder", "back_to_passage_w",
    "go_stair", "ask_tenants", "look_sash", "back_to_passage_s",
    "go_warehouse", "ask_keeper", "look_masonry", "back_to_passage_h",
    "compare_plan", "back_pinta", "write_balanced",
]


def test_campaign_is_valid_but_not_published():
    campaign = get_campaign(CAMPAIGN_ID, include_disabled=True)

    assert campaign is not None
    assert campaign.enabled is False
    assert campaign.start_scene_id == "pinta"
    assert get_campaign(CAMPAIGN_ID) is None
    assert all(item.campaign_id != CAMPAIGN_ID for item in load_campaigns())


def test_every_callback_fits_telegram_limit_and_every_scene_is_reachable():
    campaign = _campaign()
    for scene in campaign.scenes.values():
        for choice in scene.choices:
            assert len(f"tg_game:9999:{scene.scene_id}:{choice.choice_id}".encode("utf-8")) <= 64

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


def test_notebook_stays_closed_until_all_three_accounts_are_heard():
    campaign = _campaign()
    session = _play(campaign, ["hear_case", "agree_help"])

    def ids():
        return {c.choice_id for c in available_choices(campaign.scenes["passage"], session.state)}

    assert "back_pinta" not in ids()
    for steps in (
        ["go_workshop", "ask_carpenter", "back_to_passage_w"],
        ["go_stair", "ask_tenants", "back_to_passage_s"],
    ):
        for choice_id in steps:
            session = apply_choice(campaign, session, choice_id).session
        assert "back_pinta" not in ids()
    for choice_id in ["go_warehouse", "ask_keeper", "back_to_passage_h"]:
        session = apply_choice(campaign, session, choice_id).session
    assert "back_pinta" in ids()


def test_cabinet_requires_permission_before_looking_behind_it():
    campaign = _campaign()
    session = _play(campaign, ["hear_case", "agree_help", "go_workshop", "ask_carpenter"])

    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "look_behind_cabinet")
    session = apply_choice(campaign, session, "ask_cabinet").session
    session = apply_choice(campaign, session, "look_behind_cabinet").session

    assert session.state["flags"]["cabinet_seen"] is True
    assert any(k["knowledge_id"] == "old_crack" and k["status"] == "observed" for k in session.state["knowledge"])


def test_builder_needs_the_old_crack_first_and_gives_verified_knowledge():
    campaign = _campaign()
    session = _play(campaign, ["hear_case", "agree_help", "go_workshop", "ask_carpenter"])

    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "invite_builder")
    for choice_id in ("ask_cabinet", "look_behind_cabinet", "invite_builder"):
        session = apply_choice(campaign, session, choice_id).session

    assert any(k["knowledge_id"] == "builder_view" and k["status"] == "verified" for k in session.state["knowledge"])


def test_balanced_ending_is_reachable_and_leaves_one_case_open():
    campaign = _campaign()
    session = _play(campaign, BALANCED)

    assert session.status == "completed"
    assert session.scene_id == "ending_balanced"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "completed"
    assert any(k["knowledge_id"] == "sash_view" for k in session.state["knowledge"])
    assert not any(k["status"] == "verified" and k["knowledge_id"] == "sash_view" for k in session.state["knowledge"])


def test_balanced_note_is_locked_without_independent_check():
    campaign = _campaign()
    steps = [c for c in BALANCED if c not in {"invite_builder", "write_balanced"}]
    session = _play(campaign, steps)
    ids = {c.choice_id for c in available_choices(campaign.scenes["notebook"], session.state)}

    assert "write_balanced" not in ids
    assert {"write_open", "write_alarm"} <= ids


def test_alarm_note_is_allowed_but_counts_as_failure():
    campaign = _campaign()
    steps = [c for c in BALANCED if c != "write_balanced"] + ["write_alarm"]
    session = _play(campaign, steps)

    assert session.scene_id == "ending_alarm"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "failed"
    assert session.state["flags"]["alarm_written"] is True


def test_tampering_idea_changes_nothing_but_the_relationship_record():
    campaign = _campaign()
    session = _play(campaign, ["hear_case", "agree_help", "go_stair", "ask_tenants"])
    before = (dict(session.state["inventory"]), list(session.state["knowledge"]))
    session = apply_choice(campaign, session, "put_wedge_back").session

    assert (session.state["inventory"], session.state["knowledge"]) == before
    assert session.scene_id == "stair"
    assert "put_wedge_back" not in {c.choice_id for c in available_choices(campaign.scenes["stair"], session.state)}


def test_declining_at_the_start_ends_quietly():
    session = _play(_campaign(), ["decline"])

    assert session.status == "completed"
    assert session.state["quests"][CAMPAIGN_ID]["status"] == "abandoned"


def test_free_text_walks_between_places():
    campaign = _campaign()
    session = _play(campaign, ["hear_case", "agree_help"])
    scene = campaign.scenes["passage"]

    assert resolve_free_text(scene, "На склад!", session.state) == ("matched", "go_warehouse")
    assert resolve_free_text(scene, "вернуться в пинту", session.state) == ("unmatched", None)

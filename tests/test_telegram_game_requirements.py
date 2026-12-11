import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from telegram_game.content import CampaignContentError, campaign_from_dict
from telegram_game.engine import (
    GameActionError,
    apply_choice,
    available_choices,
    requirement_met,
    resolve_free_text,
)
from telegram_game.models import GameSession


def _campaign():
    return campaign_from_dict({
        "campaign_id": "explore_test",
        "title": "Explore test",
        "enabled": True,
        "start_scene_id": "street",
        "scenes": [
            {"scene_id": "street", "text": "Street.", "choices": [
                {"choice_id": "go_archive", "label": "To the archive", "next_scene_id": "archive",
                 "aliases": ["в архив"]},
                {"choice_id": "open_gate", "label": "Open the gate", "next_scene_id": "yard",
                 "aliases": ["открыть калитку"],
                 "requires": [{"type": "has_item", "item_id": "key"}]},
            ]},
            {"scene_id": "archive", "text": "Archive.", "choices": [
                {"choice_id": "take_key", "label": "Take the key", "next_scene_id": "archive",
                 "aliases": ["взять ключ"],
                 "requires": [{"type": "flag", "key": "key_taken", "negate": True}],
                 "effects": [
                     {"type": "add_item", "item_id": "key", "name": "Key", "quantity": 1},
                     {"type": "set_flag", "key": "key_taken", "value": True},
                 ]},
                {"choice_id": "go_street", "label": "Back to the street", "next_scene_id": "street",
                 "aliases": ["на улицу"]},
            ]},
            {"scene_id": "yard", "text": "Yard.", "terminal": True, "choices": []},
        ],
    })


def test_locked_choice_is_hidden_and_rejected_without_mutation():
    campaign = _campaign()
    session = GameSession.new(1, campaign)

    assert [c.choice_id for c in available_choices(campaign.scenes["street"], session.state)] == ["go_archive"]
    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "open_gate")
    assert session.version == 0 and session.scene_id == "street"


def test_free_text_ignores_locked_alias_when_state_given():
    campaign = _campaign()
    session = GameSession.new(1, campaign)
    scene = campaign.scenes["street"]

    assert resolve_free_text(scene, "открыть калитку")[0] == "matched"
    assert resolve_free_text(scene, "открыть калитку", session.state) == ("unmatched", None)


def test_walk_there_and_back_then_unlock_and_finish():
    campaign = _campaign()
    session = GameSession.new(1, campaign)
    for choice_id in ("go_archive", "take_key", "go_street", "open_gate"):
        session = apply_choice(campaign, session, choice_id).session

    assert session.status == "completed"
    assert session.state["inventory"]["key"]["quantity"] == 1


def test_one_time_pickup_cannot_repeat():
    campaign = _campaign()
    session = GameSession.new(1, campaign)
    for choice_id in ("go_archive", "take_key"):
        session = apply_choice(campaign, session, choice_id).session

    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "take_key")
    assert session.state["inventory"]["key"]["quantity"] == 1


def test_knowledge_requirement_respects_status():
    state = {"knowledge": [{"knowledge_id": "k", "status": "rumor"}], "flags": {}, "inventory": {}, "quests": {}}

    assert requirement_met(state, {"type": "knowledge", "knowledge_id": "k"}) is True
    assert requirement_met(state, {"type": "knowledge", "knowledge_id": "k", "status_in": ["verified"]}) is False
    assert requirement_met(state, {"type": "knowledge", "knowledge_id": "k", "status_in": ["rumor", "told"]}) is True


def test_quest_status_requirement_and_negate():
    state = {"knowledge": [], "flags": {}, "inventory": {}, "quests": {"q": {"status": "active"}}}

    assert requirement_met(state, {"type": "quest_status", "quest_id": "q", "status": "active"}) is True
    assert requirement_met(state, {"type": "quest_status", "quest_id": "q", "status": "active", "negate": True}) is False


def test_unknown_requirement_type_is_rejected_at_load_time():
    with pytest.raises(CampaignContentError):
        campaign_from_dict({
            "campaign_id": "bad", "title": "Bad", "start_scene_id": "a",
            "scenes": [{"scene_id": "a", "text": "A", "choices": [
                {"choice_id": "x", "label": "X", "terminal": True, "requires": [{"type": "magic"}]},
            ]}],
        })

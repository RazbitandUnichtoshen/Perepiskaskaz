import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telegram_game.content import get_campaign, load_campaigns
from telegram_game.engine import apply_choice, resolve_free_text
from telegram_game.models import GameSession


def _campaign():
    return replace(get_campaign("neighbor_in_the_rain", include_disabled=True), enabled=True)


def test_second_campaign_is_valid_but_not_published():
    campaign = get_campaign("neighbor_in_the_rain", include_disabled=True)

    assert campaign is not None
    assert campaign.enabled is False
    assert campaign.start_scene_id == "first_meeting"
    assert get_campaign("neighbor_in_the_rain") is None
    assert load_campaigns() == []


def test_aliases_are_unambiguous_within_each_scene():
    for scene in _campaign().scenes.values():
        seen = {}
        for choice in scene.choices:
            for alias in choice.aliases:
                assert alias not in seen, (scene.scene_id, alias)
                seen[alias] = choice.choice_id


def test_free_text_matches_only_exact_alias_and_unknown_input_changes_nothing():
    campaign = _campaign()
    scene = campaign.scenes["first_meeting"]

    assert resolve_free_text(scene, "Уйти") == ("matched", "leave")
    assert resolve_free_text(scene, "") == ("empty", None)
    assert resolve_free_text(scene, "а давай взорвём табурет")[0] == "unmatched"


def test_silent_wait_ends_campaign_without_relationship():
    campaign = _campaign()
    session = GameSession.new(12345, campaign)
    result = apply_choice(campaign, session, "wait_quietly")

    assert result.session.status == "completed"
    assert result.session.state["relationships"] == {}
    assert result.session.state["quests"]["neighbor_in_the_rain"]["status"] == "abandoned"


def test_honest_delivery_records_told_knowledge_and_completes_quest():
    campaign = _campaign()
    session = GameSession.new(12345, campaign)
    for choice_id in ("offer_help", "respect_boundary", "deliver_note_honestly"):
        session = apply_choice(campaign, session, choice_id).session

    assert session.status == "completed"
    assert session.state["flags"]["note_delivered_honestly"] is True
    answer = next(k for k in session.state["knowledge"] if k["knowledge_id"] == "tarn_answer")
    assert answer["status"] == "told" and answer["source"] == "Тарн"
    assert session.state["quests"]["neighbor_in_the_rain"]["status"] == "completed"


def test_distorted_message_is_a_real_outcome_and_marks_failure():
    campaign = _campaign()
    session = GameSession.new(12345, campaign)
    for choice_id in ("ask_workshop", "leave_busy_person", "distort_message"):
        session = apply_choice(campaign, session, choice_id).session

    assert session.status == "completed"
    assert session.state["flags"]["distorted_tarn_answer"] is True
    assert session.state["quests"]["neighbor_in_the_rain"]["status"] == "failed"


def test_two_players_do_not_share_progress():
    campaign = _campaign()
    first = apply_choice(campaign, GameSession.new(1, campaign), "offer_help").session
    second = GameSession.new(2, campaign)

    assert "met_leven" in first.state["flags"]
    assert "met_leven" not in second.state["flags"]

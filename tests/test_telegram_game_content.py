import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telegram_game.content import get_campaign, load_campaigns
from telegram_game.engine import apply_choice
from telegram_game.models import GameSession


def test_first_campaign_is_valid_but_not_published():
    campaign = get_campaign("unaddressed_letter", include_disabled=True)

    assert campaign is not None
    assert campaign.enabled is False
    assert campaign.source_status == "ready_to_discuss"
    assert campaign.start_scene_id == "letter_found"
    assert get_campaign("unaddressed_letter") is None
    assert load_campaigns() == []


def test_first_campaign_starts_with_observed_letter_and_open_thread():
    campaign = replace(get_campaign("unaddressed_letter", include_disabled=True), enabled=True)
    session = GameSession.new(12345, campaign)

    assert session.state["flags"]["letter_found"] is True
    assert session.state["knowledge"][0]["status"] == "observed"
    assert session.state["quests"]["letter_without_address"]["status"] == "active"
    assert session.state["threads"][0]["status"] == "open"


def test_player_advice_is_recorded_separately_from_skaz_response():
    campaign = replace(get_campaign("unaddressed_letter", include_disabled=True), enabled=True)
    session = GameSession.new(12345, campaign)

    result = apply_choice(campaign, session, "ask_permission_to_inspect")

    assert result.event["advice_resolution"] == "modified"
    assert "вскрывать" in result.event["skaz_reply"].casefold()
    assert result.session.scene_id == "custodian_permission"


def test_rumor_keeps_source_and_unverified_status():
    campaign = replace(get_campaign("unaddressed_letter", include_disabled=True), enabled=True)
    session = GameSession.new(12345, campaign)
    first = apply_choice(campaign, session, "ask_keeper")
    result = apply_choice(campaign, first.session, "ask_tirsa")

    rumor = next(item for item in result.session.state["knowledge"] if item["knowledge_id"] == "tirsa_rumor")
    assert result.session.scene_id == "tirsa_rumor"
    assert rumor["status"] == "rumor"
    assert rumor["source"] == "Тирса"


def test_entering_terminal_scene_completes_the_campaign():
    campaign = replace(get_campaign("unaddressed_letter", include_disabled=True), enabled=True)
    session = GameSession.new(12345, campaign)
    first = apply_choice(campaign, session, "ask_keeper")
    result = apply_choice(campaign, first.session, "leave_after_permission")

    assert result.session.status == "completed"
    assert result.scene.scene_id == "ending_left_alone"
    assert result.scene.terminal is True
    assert result.session.state["quests"]["letter_without_address"]["status"] == "abandoned"

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from telegram_game.engine import GameActionError, apply_choice, resolve_free_text
from telegram_game.models import Campaign, Choice, Scene, GameSession


def sample_campaign(enabled=True):
    return Campaign(
        campaign_id="test_campaign",
        title="Test campaign",
        start_scene_id="start",
        enabled=enabled,
        scenes={
            "start": Scene(
                scene_id="start",
                text="A sealed letter lies on the table.",
                choices=(
                    Choice(
                        choice_id="ask_permission",
                        label="Ask permission",
                        next_scene_id="inspect",
                        aliases=("спросить разрешения",),
                        effects=(
                            {"type": "set_flag", "key": "permission_requested", "value": True},
                            {
                                "type": "add_knowledge",
                                "knowledge_id": "letter_seen",
                                "text": "The envelope has three knots.",
                                "source": "direct_observation",
                                "status": "observed",
                            },
                        ),
                    ),
                    Choice(
                        choice_id="leave",
                        label="Leave it alone",
                        terminal=True,
                    ),
                ),
            ),
            "inspect": Scene(
                scene_id="inspect",
                text="The outside of the envelope may be inspected.",
                terminal=False,
            ),
        },
    )


def test_new_session_starts_with_clean_player_scoped_state():
    campaign = sample_campaign()
    first = GameSession.new(101, campaign)
    second = GameSession.new(202, campaign)

    assert first.scene_id == "start"
    assert first.status == "active"
    assert first.state["inventory"] == {}
    assert first.state["knowledge"] == []
    assert first.player_id != second.player_id
    assert first.state is not second.state


def test_unpublished_campaign_cannot_start():
    with pytest.raises(ValueError, match="not published"):
        GameSession.new(101, sample_campaign(enabled=False))


def test_choice_applies_only_authored_effects_and_advances_scene():
    campaign = sample_campaign()
    session = GameSession.new(101, campaign)

    result = apply_choice(campaign, session, "ask_permission")

    assert result.session.scene_id == "inspect"
    assert result.session.status == "active"
    assert result.session.version == 1
    assert result.session.state["flags"]["permission_requested"] is True
    assert result.session.state["knowledge"] == [{
        "knowledge_id": "letter_seen",
        "text": "The envelope has three knots.",
        "source": "direct_observation",
        "status": "observed",
    }]
    assert session.scene_id == "start"
    assert session.state["knowledge"] == []


def test_terminal_choice_completes_campaign():
    campaign = sample_campaign()
    session = GameSession.new(101, campaign)

    result = apply_choice(campaign, session, "leave")

    assert result.session.status == "completed"
    assert result.scene is None
    assert result.session.scene_id == "start"


def test_choice_from_another_scene_is_rejected_without_mutation():
    campaign = sample_campaign()
    session = GameSession.new(101, campaign)

    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "not_a_choice")

    assert session.version == 0
    assert session.scene_id == "start"


def test_free_text_only_matches_exact_authored_aliases():
    scene = sample_campaign().scenes["start"]

    assert resolve_free_text(scene, "СПРОСИТЬ РАЗРЕШЕНИЯ!") == ("matched", "ask_permission")
    assert resolve_free_text(scene, "может быть спросить разрешения?") == ("unmatched", None)
    assert resolve_free_text(scene, "") == ("empty", None)


def test_invalid_effect_does_not_mutate_original_session():
    campaign = Campaign(
        campaign_id="bad_effect",
        title="Bad effect",
        start_scene_id="start",
        enabled=True,
        scenes={
            "start": Scene(
                scene_id="start",
                text="Start",
                choices=(
                    Choice(
                        choice_id="bad",
                        label="Bad",
                        terminal=True,
                        effects=({"type": "remove_item", "item_id": "missing", "quantity": 1},),
                    ),
                ),
            )
        },
    )
    session = GameSession.new(101, campaign)

    with pytest.raises(GameActionError, match="not available"):
        apply_choice(campaign, session, "bad")

    assert session.version == 0
    assert session.state["inventory"] == {}

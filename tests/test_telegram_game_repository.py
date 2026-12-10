import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from telegram_game.engine import apply_choice
from telegram_game.models import Campaign, Choice, Scene
from telegram_game.repository import (
    commit_turn,
    create_session,
    change_session_status,
    ensure_schema,
    event_history,
    load_active_session,
    load_session,
)


def sample_campaign():
    return Campaign(
        campaign_id="letter_test",
        title="Letter test",
        start_scene_id="found",
        enabled=True,
        scenes={
            "found": Scene(
                scene_id="found",
                text="A letter is found.",
                choices=(
                    Choice(
                        choice_id="ask",
                        label="Ask the keeper",
                        next_scene_id="keeper",
                    ),
                ),
            ),
            "keeper": Scene(scene_id="keeper", text="The keeper answers.", terminal=True),
        },
    )


def open_db():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    ensure_schema(connection)
    return connection


def test_sessions_are_isolated_by_player_and_campaign():
    connection = open_db()
    campaign = sample_campaign()

    first, created_first = create_session(connection, 1001, campaign, "2026-12-10T00:00:00Z")
    second, created_second = create_session(connection, 2002, campaign, "2026-12-10T00:00:00Z")

    assert created_first and created_second
    assert first.player_id == 1001
    assert second.player_id == 2002
    assert load_session(connection, 1001, campaign.campaign_id).scene_id == "found"
    assert load_session(connection, 2002, campaign.campaign_id).scene_id == "found"


def test_create_session_never_resets_existing_progress():
    connection = open_db()
    campaign = sample_campaign()
    session, created = create_session(connection, 1001, campaign, "2026-12-10T00:00:00Z")
    assert created

    turn = apply_choice(campaign, session, "ask")
    assert commit_turn(
        connection, turn.session, expected_version=0, update_id=77,
        event=turn.event, created_at="2026-12-10T00:01:00Z",
    ) == "committed"

    resumed, created_again = create_session(connection, 1001, campaign, "2026-12-10T00:02:00Z")
    assert not created_again
    assert resumed.scene_id == "keeper"
    assert resumed.version == 1


def test_turn_commit_is_atomic_idempotent_and_version_checked():
    connection = open_db()
    campaign = sample_campaign()
    session, _ = create_session(connection, 1001, campaign, "2026-12-10T00:00:00Z")
    turn = apply_choice(campaign, session, "ask")

    assert commit_turn(
        connection, turn.session, expected_version=0, update_id=88,
        event=turn.event, created_at="2026-12-10T00:01:00Z",
    ) == "committed"
    assert commit_turn(
        connection, turn.session, expected_version=0, update_id=88,
        event=turn.event, created_at="2026-12-10T00:02:00Z",
    ) == "duplicate"
    assert commit_turn(
        connection, turn.session, expected_version=0, update_id=89,
        event=turn.event, created_at="2026-12-10T00:03:00Z",
    ) == "conflict"

    stored = load_session(connection, 1001, campaign.campaign_id)
    assert stored.scene_id == "keeper"
    assert stored.version == 1
    assert len(event_history(connection, 1001, campaign.campaign_id)) == 1


def test_player_cannot_read_another_players_campaign_state():
    connection = open_db()
    campaign = sample_campaign()
    create_session(connection, 1001, campaign, "2026-12-10T00:00:00Z")

    assert load_session(connection, 2002, campaign.campaign_id) is None



def test_owner_can_create_disabled_draft_but_existing_save_can_resume():
    from dataclasses import replace

    connection = open_db()
    draft = replace(sample_campaign(), enabled=False)
    session, created = create_session(
        connection, 1001, draft, "2026-12-10T00:00:00Z", allow_unpublished=True
    )
    assert created
    assert session.status == "active"

    resumed, created_again = create_session(
        connection, 1001, draft, "2026-12-10T00:01:00Z", allow_unpublished=False
    )
    assert not created_again
    assert resumed.scene_id == session.scene_id


def test_pause_and_resume_are_versioned_and_persisted():
    connection = open_db()
    campaign = sample_campaign()
    session, _ = create_session(connection, 1001, campaign, "2026-12-10T00:00:00Z")

    assert load_active_session(connection, 1001).status == "active"
    assert change_session_status(
        connection, session, "paused", update_id=90, created_at="2026-12-10T00:01:00Z"
    ) == "committed"
    paused = load_session(connection, 1001, campaign.campaign_id)
    assert paused.status == "paused"
    assert load_active_session(connection, 1001) is None

    assert change_session_status(
        connection, paused, "active", update_id=91, created_at="2026-12-10T00:02:00Z"
    ) == "committed"
    active = load_active_session(connection, 1001)
    assert active.status == "active"
    assert active.version == 2


def test_repository_rejects_non_incrementing_version():
    import pytest

    connection = open_db()
    campaign = sample_campaign()
    session, _ = create_session(connection, 1001, campaign, "2026-12-10T00:00:00Z")
    turn = apply_choice(campaign, session, "ask")

    with pytest.raises(ValueError, match="version transition"):
        commit_turn(
            connection, turn.session, expected_version=1, update_id=92,
            event=turn.event, created_at="2026-12-10T00:01:00Z",
        )

from __future__ import annotations

import copy
import sqlite3

from .models import GameSession
from .repository import _decode_session, commit_turn, ensure_schema

_COLUMNS = "player_id,campaign_id,status,scene_id,state_json,version"


def load_current_session(connection: sqlite3.Connection, player_id: int) -> GameSession | None:
    """Most recently updated unfinished (active or paused) session of the player."""
    ensure_schema(connection)
    row = connection.execute(
        f"SELECT {_COLUMNS} FROM telegram_game_sessions "
        "WHERE player_id=? AND status IN ('active','paused') "
        "ORDER BY updated_at DESC, rowid DESC LIMIT 1",
        (int(player_id),),
    ).fetchone()
    return _decode_session(row)


def load_latest_session(connection: sqlite3.Connection, player_id: int) -> GameSession | None:
    """Most recently updated session of the player in any status."""
    ensure_schema(connection)
    row = connection.execute(
        f"SELECT {_COLUMNS} FROM telegram_game_sessions "
        "WHERE player_id=? ORDER BY updated_at DESC, rowid DESC LIMIT 1",
        (int(player_id),),
    ).fetchone()
    return _decode_session(row)


def abandon_session(
    connection: sqlite3.Connection,
    session: GameSession,
    update_id: int,
    created_at: str,
) -> str:
    """Close an unfinished session as abandoned. Progress and history stay in the database."""
    if session.status not in {"active", "paused"}:
        return "closed"
    updated = copy.deepcopy(session)
    updated.status = "abandoned"
    updated.version += 1
    event = {
        "campaign_id": session.campaign_id,
        "scene_id": session.scene_id,
        "choice_id": "__status_abandoned__",
        "summary": "Game session abandoned by the player",
        "version": updated.version,
    }
    return commit_turn(
        connection,
        updated,
        expected_version=session.version,
        update_id=update_id,
        event=event,
        created_at=created_at,
    )

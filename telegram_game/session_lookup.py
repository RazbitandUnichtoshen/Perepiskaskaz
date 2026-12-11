from __future__ import annotations

import sqlite3

from .models import GameSession
from .repository import _decode_session, ensure_schema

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

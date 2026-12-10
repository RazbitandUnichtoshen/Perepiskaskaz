from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from typing import Any

from .models import Campaign, GameSession


def ensure_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS telegram_game_sessions (
            player_id INTEGER NOT NULL,
            campaign_id TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('active','paused','completed','abandoned')),
            scene_id TEXT NOT NULL,
            state_json TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY(player_id, campaign_id)
        );
        CREATE TABLE IF NOT EXISTS telegram_game_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id INTEGER NOT NULL,
            campaign_id TEXT NOT NULL,
            update_id INTEGER NOT NULL,
            scene_id TEXT NOT NULL,
            choice_id TEXT NOT NULL,
            event_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(player_id, campaign_id, update_id)
        );
        CREATE INDEX IF NOT EXISTS idx_telegram_game_events_session
        ON telegram_game_events(player_id, campaign_id, id);
        """
    )


def _decode_session(row: sqlite3.Row | tuple | None) -> GameSession | None:
    if row is None:
        return None
    return GameSession(
        player_id=int(row["player_id"]),
        campaign_id=str(row["campaign_id"]),
        status=str(row["status"]),
        scene_id=str(row["scene_id"]),
        state=json.loads(row["state_json"]),
        version=int(row["version"]),
    )


def load_session(
    connection: sqlite3.Connection, player_id: int, campaign_id: str
) -> GameSession | None:
    ensure_schema(connection)
    row = connection.execute(
        "SELECT player_id,campaign_id,status,scene_id,state_json,version "
        "FROM telegram_game_sessions WHERE player_id=? AND campaign_id=?",
        (int(player_id), str(campaign_id)),
    ).fetchone()
    return _decode_session(row)


def create_session(
    connection: sqlite3.Connection,
    player_id: int,
    campaign: Campaign,
    created_at: str,
) -> tuple[GameSession, bool]:
    """Create once; repeated /play never resets or overwrites progress."""
    ensure_schema(connection)
    candidate = GameSession.new(player_id, campaign)
    connection.execute("BEGIN IMMEDIATE")
    try:
        cursor = connection.execute(
            "INSERT OR IGNORE INTO telegram_game_sessions "
            "(player_id,campaign_id,status,scene_id,state_json,version,created_at,updated_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                candidate.player_id,
                candidate.campaign_id,
                candidate.status,
                candidate.scene_id,
                json.dumps(candidate.state, ensure_ascii=False, sort_keys=True),
                candidate.version,
                str(created_at),
                str(created_at),
            ),
        )
        created = cursor.rowcount == 1
        row = connection.execute(
            "SELECT player_id,campaign_id,status,scene_id,state_json,version "
            "FROM telegram_game_sessions WHERE player_id=? AND campaign_id=?",
            (candidate.player_id, candidate.campaign_id),
        ).fetchone()
        connection.commit()
        return _decode_session(row), created
    except Exception:
        connection.rollback()
        raise


def commit_turn(
    connection: sqlite3.Connection,
    session: GameSession,
    expected_version: int,
    update_id: int,
    event: dict[str, Any],
    created_at: str,
) -> str:
    """Atomically persist one transition and its receipt; safe against Telegram replays."""
    ensure_schema(connection)
    connection.execute("BEGIN IMMEDIATE")
    try:
        existing = connection.execute(
            "SELECT 1 FROM telegram_game_events "
            "WHERE player_id=? AND campaign_id=? AND update_id=?",
            (session.player_id, session.campaign_id, int(update_id)),
        ).fetchone()
        if existing:
            connection.rollback()
            return "duplicate"

        cursor = connection.execute(
            "UPDATE telegram_game_sessions SET status=?,scene_id=?,state_json=?,"
            "version=?,updated_at=? WHERE player_id=? AND campaign_id=? AND version=?",
            (
                session.status,
                session.scene_id,
                json.dumps(session.state, ensure_ascii=False, sort_keys=True),
                session.version,
                str(created_at),
                session.player_id,
                session.campaign_id,
                int(expected_version),
            ),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            return "conflict"

        connection.execute(
            "INSERT INTO telegram_game_events "
            "(player_id,campaign_id,update_id,scene_id,choice_id,event_json,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (
                session.player_id,
                session.campaign_id,
                int(update_id),
                str(event.get("scene_id") or ""),
                str(event.get("choice_id") or ""),
                json.dumps(event, ensure_ascii=False, sort_keys=True),
                str(created_at),
            ),
        )
        connection.commit()
        return "committed"
    except Exception:
        connection.rollback()
        raise


def event_history(
    connection: sqlite3.Connection, player_id: int, campaign_id: str
) -> list[dict[str, Any]]:
    ensure_schema(connection)
    rows = connection.execute(
        "SELECT update_id,scene_id,choice_id,event_json,created_at "
        "FROM telegram_game_events WHERE player_id=? AND campaign_id=? ORDER BY id",
        (int(player_id), str(campaign_id)),
    ).fetchall()
    return [
        {
            "update_id": int(row["update_id"]),
            "scene_id": str(row["scene_id"]),
            "choice_id": str(row["choice_id"]),
            "event": json.loads(row["event_json"]),
            "created_at": str(row["created_at"]),
        }
        for row in rows
    ]

import sqlite3
from pathlib import Path

DB = Path(__file__).with_name("group_chronicle.db")
BUSY_TIMEOUT_MS = 30_000


def connect():
    c = sqlite3.connect(DB, timeout=BUSY_TIMEOUT_MS / 1000)
    c.row_factory = sqlite3.Row
    c.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    return c


def init_db():
    with connect() as c:
        # WAL lets readers continue while a write transaction is in progress.
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS settings(chat_id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, display_name TEXT NOT NULL, message TEXT NOT NULL, telegram_message_id INTEGER, created_at TEXT, analysed INTEGER NOT NULL DEFAULT 0);
        CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id,id);
        CREATE INDEX IF NOT EXISTS idx_messages_pending ON messages(chat_id,analysed,id);
        CREATE TABLE IF NOT EXISTS profiles(chat_id INTEGER NOT NULL,user_id INTEGER NOT NULL,display_name TEXT NOT NULL,profile TEXT NOT NULL,PRIMARY KEY(chat_id,user_id));
        CREATE TABLE IF NOT EXISTS group_lore(chat_id INTEGER PRIMARY KEY,summary TEXT NOT NULL);
        """)


def is_enabled(chat):
    with connect() as c:
        r = c.execute("SELECT enabled FROM settings WHERE chat_id=?", (chat,)).fetchone()
        return bool(r and r["enabled"])


def set_enabled(chat, value):
    with connect() as c:
        c.execute(
            "INSERT INTO settings(chat_id,enabled) VALUES(?,?) "
            "ON CONFLICT(chat_id) DO UPDATE SET enabled=excluded.enabled",
            (chat, int(value)),
        )


def save_message(chat, user, name, message, msg_id, created):
    with connect() as c:
        c.execute(
            "INSERT INTO messages(chat_id,user_id,display_name,message,telegram_message_id,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (chat, user, name, message, msg_id, created),
        )


def get_recent_messages(chat, limit=100, only_unanalysed=False):
    with connect() as c:
        q = "SELECT * FROM messages WHERE chat_id=?"
        args = [chat]
        if only_unanalysed:
            q += " AND analysed=0"
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in reversed(c.execute(q, args).fetchall())]


def count_unanalysed(chat):
    with connect() as c:
        return c.execute(
            "SELECT COUNT(*) FROM messages WHERE chat_id=? AND analysed=0", (chat,)
        ).fetchone()[0]


def mark_analysed(ids):
    ids = list(ids)
    if not ids:
        return
    with connect() as c:
        c.executemany("UPDATE messages SET analysed=1 WHERE id=?", [(i,) for i in ids])


def get_profile(chat, user):
    with connect() as c:
        r = c.execute(
            "SELECT profile FROM profiles WHERE chat_id=? AND user_id=?", (chat, user)
        ).fetchone()
        return r["profile"] if r else None


def save_profile(chat, user, name, profile):
    with connect() as c:
        c.execute(
            "INSERT INTO profiles VALUES(?,?,?,?) "
            "ON CONFLICT(chat_id,user_id) DO UPDATE SET "
            "display_name=excluded.display_name,profile=excluded.profile",
            (chat, user, name, profile),
        )


def get_group_summary(chat):
    with connect() as c:
        r = c.execute("SELECT summary FROM group_lore WHERE chat_id=?", (chat,)).fetchone()
        return r["summary"] if r else None


def save_group_summary(chat, summary):
    with connect() as c:
        c.execute(
            "INSERT INTO group_lore VALUES(?,?) "
            "ON CONFLICT(chat_id) DO UPDATE SET summary=excluded.summary",
            (chat, summary),
        )

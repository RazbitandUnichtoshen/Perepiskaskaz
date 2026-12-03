import os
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
        CREATE TABLE IF NOT EXISTS group_memory(chat_id INTEGER PRIMARY KEY,memory_json TEXT NOT NULL,updated_at TEXT NOT NULL);
        """)
    # Group history may contain sensitive volunteered details. On POSIX hosts
    # (including Termux), keep the SQLite database readable only by its owner.
    if os.name == "posix":
        try:
            DB.chmod(0o600)
        except OSError:
            pass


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


def get_chat_stats(chat):
    with connect() as c:
        row = c.execute(
            "SELECT COUNT(*) AS messages, COUNT(DISTINCT user_id) AS participants, "
            "MIN(created_at) AS first_message, MAX(created_at) AS last_message, "
            "COALESCE(SUM(CASE WHEN analysed=0 THEN 1 ELSE 0 END),0) AS pending "
            "FROM messages WHERE chat_id=?",
            (chat,),
        ).fetchone()
    return dict(row)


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




def import_messages(chat, rows):
    """Import Telegram Desktop export rows once, preserving original message IDs."""
    inserted = 0
    with connect() as c:
        existing = {
            row[0] for row in c.execute(
                "SELECT telegram_message_id FROM messages WHERE chat_id=? AND telegram_message_id IS NOT NULL",
                (chat,),
            )
        }
        for row in rows:
            msg_id = int(row["telegram_message_id"])
            if msg_id in existing:
                continue
            c.execute(
                "INSERT INTO messages(chat_id,user_id,display_name,message,telegram_message_id,created_at,analysed) "
                "VALUES(?,?,?,?,?,?,1)",
                (chat, int(row["user_id"]), str(row["display_name"])[:120],
                 str(row["message"]), msg_id, str(row["created_at"])),
            )
            existing.add(msg_id)
            inserted += 1
    return inserted


def _search_tokens(value):
    """Normalize Russian/English query words and discard common filler."""
    import re
    stop = {
        "это", "как", "что", "где", "когда", "кто", "или", "для", "при",
        "про", "вот", "так", "там", "тут", "мне", "тебе", "ему", "она",
        "они", "мы", "вы", "the", "and", "for", "with", "from", "that",
        "this", "was", "were", "are", "you", "your",
    }
    tokens = []
    for token in re.findall(r"[а-яёa-z0-9]{3,}", (value or "").lower()):
        if token in stop:
            continue
        if re.search(r"[а-яё]", token):
            for suffix in (
                "иями", "ями", "ами", "ого", "ему", "ому", "ыми", "ими",
                "иях", "ать", "ять", "ить", "ешь", "ете", "ишь", "ите",
                "ов", "ев", "ей", "ам", "ям", "ах", "ях", "ом", "ем",
                "ой", "ый", "ий", "ая", "яя", "ое", "ее", "ые", "ие",
                "ую", "юю", "а", "я", "ы", "и", "у", "ю", "е", "о",
            ):
                if len(token) > len(suffix) + 2 and token.endswith(suffix):
                    token = token[:-len(suffix)]
                    break
        if len(token) >= 3:
            tokens.append(token)
    return list(dict.fromkeys(tokens))[:10]


def search_messages(chat, query, limit=8):
    """Retrieve locally matching messages without sending the archive to an AI API."""
    terms = _search_tokens(query)
    if not terms:
        return []
    ranked = []
    with connect() as c:
        cursor = c.execute(
            "SELECT * FROM messages WHERE chat_id=? ORDER BY id DESC",
            (chat,),
        )
        for row in cursor:
            message = row["message"].casefold()
            score = sum(message.count(term) for term in terms)
            if score:
                ranked.append((score, row["id"], dict(row)))
    ranked.sort(key=lambda item: (-item[0], -item[1]))
    return [item[2] for item in ranked[:max(1, min(int(limit), 20))]]


def get_group_memory(chat):
    import json
    with connect() as c:
        row = c.execute(
            "SELECT memory_json FROM group_memory WHERE chat_id=?", (chat,)
        ).fetchone()
    if not row:
        return {key: [] for key in ("events", "running_jokes", "shared_facts", "open_threads", "participant_facts", "relationships", "preferences", "personal_context")}
    try:
        value = json.loads(row["memory_json"])
    except (TypeError, ValueError):
        return {key: [] for key in ("events", "running_jokes", "shared_facts", "open_threads", "participant_facts", "relationships", "preferences", "personal_context")}
    if not isinstance(value, dict):
        return {key: [] for key in ("events", "running_jokes", "shared_facts", "open_threads", "participant_facts", "relationships", "preferences", "personal_context")}
    return value


def save_group_memory(chat, memory, updated_at):
    import json
    with connect() as c:
        c.execute(
            "INSERT INTO group_memory(chat_id,memory_json,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(chat_id) DO UPDATE SET "
            "memory_json=excluded.memory_json,updated_at=excluded.updated_at",
            (chat, json.dumps(memory, ensure_ascii=False), updated_at),
        )


def forget_user_data(chat, user):
    """Remove a member's messages and invalidate all derived group records."""
    with connect() as c:
        count = c.execute(
            "SELECT COUNT(*) FROM messages WHERE chat_id=? AND user_id=?",
            (chat, user),
        ).fetchone()[0]
        c.execute("DELETE FROM messages WHERE chat_id=? AND user_id=?", (chat, user))
        # Other portraits may indirectly reference the member being forgotten.
        # Clear all portraits; they can be rebuilt from remaining messages.
        c.execute("DELETE FROM profiles WHERE chat_id=?", (chat,))
        c.execute("DELETE FROM group_memory WHERE chat_id=?", (chat,))
        c.execute("DELETE FROM group_lore WHERE chat_id=?", (chat,))
        # Rebuild summaries only from remaining source messages so deleted
        # messages do not survive solely inside a derived summary.
        c.execute("UPDATE messages SET analysed=0 WHERE chat_id=?", (chat,))
        return count

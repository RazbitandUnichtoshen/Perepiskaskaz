import os
import sqlite3
import json
import time
from pathlib import Path

DB = Path(os.getenv("SKAZ_DATA_DIR", str(Path(__file__).parent))) / "group_chronicle.db"
BUSY_TIMEOUT_MS = 30_000
_MESSAGE_FTS5_AVAILABLE = False


class _ClosingConnection(sqlite3.Connection):
    """Preserve sqlite3 transaction semantics while always releasing the handle."""

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def connect():
    c = sqlite3.connect(
        DB,
        timeout=BUSY_TIMEOUT_MS / 1000,
        factory=_ClosingConnection,
    )
    c.row_factory = sqlite3.Row
    c.execute(f"PRAGMA busy_timeout={BUSY_TIMEOUT_MS}")
    # WAL + FULL makes every committed transaction durable across process/OS crashes.
    # This is connection-local, so set it for every connection, not only init_db().
    c.execute("PRAGMA synchronous=FULL")
    return c


def init_db():
    with connect() as c:
        # WAL lets readers continue while a write transaction is in progress.
        c.execute("PRAGMA journal_mode=WAL")
        consent_table_existed = c.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_consents'"
        ).fetchone() is not None
        c.execute("PRAGMA synchronous=FULL")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS settings(chat_id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS chat_archive_sync(chat_id INTEGER PRIMARY KEY,last_upload_epoch REAL NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS group_proactive(chat_id INTEGER PRIMARY KEY,last_sent_at TEXT NOT NULL,last_message TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS memory_consents(chat_id INTEGER NOT NULL,user_id INTEGER NOT NULL,enabled INTEGER NOT NULL DEFAULT 0,updated_at TEXT NOT NULL,explicit INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(chat_id,user_id));
        CREATE TABLE IF NOT EXISTS private_contacts(chat_id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 1, last_user_at TEXT NOT NULL, last_sent_at TEXT);
        CREATE TABLE IF NOT EXISTS user_preferences(user_id INTEGER PRIMARY KEY, preferred_name TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, display_name TEXT NOT NULL, message TEXT NOT NULL, telegram_message_id INTEGER, created_at TEXT, analysed INTEGER NOT NULL DEFAULT 0, person_analysed INTEGER NOT NULL DEFAULT 0);\n        CREATE TABLE IF NOT EXISTS telegram_message_receipts(chat_id INTEGER NOT NULL, telegram_message_id INTEGER NOT NULL, recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(chat_id,telegram_message_id));
        CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id,id);
        CREATE INDEX IF NOT EXISTS idx_messages_pending ON messages(chat_id,analysed,id);
        CREATE TABLE IF NOT EXISTS profiles(chat_id INTEGER NOT NULL,user_id INTEGER NOT NULL,display_name TEXT NOT NULL,profile TEXT NOT NULL,PRIMARY KEY(chat_id,user_id));
        CREATE TABLE IF NOT EXISTS person_profiles(user_id INTEGER PRIMARY KEY,display_name TEXT NOT NULL,profile TEXT NOT NULL,group_profile TEXT NOT NULL DEFAULT '',updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS person_memory_revisions(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL,memory_json TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_person_memory_revisions_user ON person_memory_revisions(user_id,id);
        CREATE TABLE IF NOT EXISTS group_lore(chat_id INTEGER PRIMARY KEY,summary TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS group_memory(chat_id INTEGER PRIMARY KEY,memory_json TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_diary(id INTEGER PRIMARY KEY AUTOINCREMENT,chat_id INTEGER NOT NULL,user_id INTEGER,reply TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_world_state(state_key TEXT PRIMARY KEY,state_json TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_adventures(day_index INTEGER PRIMARY KEY,event_json TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_life_ledger(day_index INTEGER PRIMARY KEY,entries_json TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_creative_story_state(
            story_id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'available' CHECK(status IN ('available','active','completed')),
            next_scene_id TEXT,
            last_day INTEGER,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS skaz_creative_story_events(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            choice_id TEXT NOT NULL,
            summary TEXT NOT NULL,
            next_scene_id TEXT,
            day_index INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(story_id,scene_id,day_index)
        );
        CREATE INDEX IF NOT EXISTS idx_skaz_creative_events_day ON skaz_creative_story_events(day_index,id);
        CREATE TABLE IF NOT EXISTS skaz_creative_story_npc_effects(
            story_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            day_index INTEGER NOT NULL,
            npc_id TEXT NOT NULL,
            npc_name TEXT NOT NULL,
            location TEXT NOT NULL,
            summary TEXT NOT NULL,
            relationship_effect_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY(story_id,scene_id,day_index,npc_id)
        );
        CREATE INDEX IF NOT EXISTS idx_skaz_creative_npc_history
        ON skaz_creative_story_npc_effects(npc_id,day_index);
        CREATE TABLE IF NOT EXISTS skaz_life_choices(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            day_index INTEGER NOT NULL UNIQUE,
            prompt TEXT NOT NULL,
            options_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','chosen','expired')),
            selected_key TEXT,
            consequence TEXT,
            focus_project TEXT,
            created_at TEXT NOT NULL,
            resolved_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_skaz_life_choices_status ON skaz_life_choices(status,day_index DESC);
        CREATE TABLE IF NOT EXISTS skaz_artifact_consultations(
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
            artifact_id TEXT NOT NULL, prompt_message_id INTEGER NOT NULL, advice TEXT, decision_reply TEXT,
            outcome_reply TEXT, status TEXT NOT NULL DEFAULT 'awaiting_advice' CHECK(status IN ('awaiting_advice','advice_received','considered','outcome_reported')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL, decision_day INTEGER, followup_day INTEGER,
            UNIQUE(chat_id,prompt_message_id)
        );
        CREATE INDEX IF NOT EXISTS idx_skaz_artifact_consultations_person ON skaz_artifact_consultations(chat_id,user_id,status,id DESC);
        CREATE TABLE IF NOT EXISTS skaz_projects(slug TEXT PRIMARY KEY,title TEXT NOT NULL,description TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','completed')),progress INTEGER NOT NULL DEFAULT 0,target INTEGER NOT NULL,start_day INTEGER NOT NULL,last_progress_day INTEGER,completed_day INTEGER,milestone_json TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_skaz_projects_status ON skaz_projects(status,start_day);
        CREATE TABLE IF NOT EXISTS skaz_project_log(id INTEGER PRIMARY KEY AUTOINCREMENT,project_slug TEXT NOT NULL,day_index INTEGER NOT NULL,event_type TEXT NOT NULL CHECK(event_type IN ('milestone','completed')),description TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(project_slug,day_index));
        CREATE TABLE IF NOT EXISTS skaz_shop_wallet(wallet_id TEXT PRIMARY KEY,coins INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_shop_inventory(item_id TEXT PRIMARY KEY,quantity INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS skaz_shop_purchases(id INTEGER PRIMARY KEY AUTOINCREMENT,item_id TEXT NOT NULL,item_name TEXT NOT NULL,quantity INTEGER NOT NULL,unit_price INTEGER NOT NULL,total_price INTEGER NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_shop_visits(day_index INTEGER PRIMARY KEY,attendant TEXT NOT NULL,scene_json TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_npc_encounters(day_index INTEGER PRIMARY KEY,npc_id TEXT NOT NULL,npc_name TEXT NOT NULL,location TEXT NOT NULL,scene TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_skaz_npc_encounters_npc ON skaz_npc_encounters(npc_id,day_index);
        CREATE TABLE IF NOT EXISTS skaz_canon_stories(event_key TEXT PRIMARY KEY,character_id TEXT NOT NULL,character_name TEXT NOT NULL,day_index INTEGER NOT NULL,event_type TEXT NOT NULL,title TEXT NOT NULL,summary TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_skaz_canon_stories_character_day ON skaz_canon_stories(character_id,day_index DESC);
        CREATE TABLE IF NOT EXISTS skaz_npc_relationships(npc_id TEXT PRIMARY KEY,npc_name TEXT NOT NULL,encounters INTEGER NOT NULL DEFAULT 0,first_day INTEGER NOT NULL,last_day INTEGER NOT NULL,last_location TEXT NOT NULL,bond TEXT NOT NULL,trust INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS skaz_npc_events(id INTEGER PRIMARY KEY AUTOINCREMENT,npc_id TEXT NOT NULL,npc_name TEXT NOT NULL,day_index INTEGER NOT NULL,event_type TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'pending',created_at TEXT NOT NULL,location TEXT NOT NULL DEFAULT '',UNIQUE(npc_id,day_index));
        CREATE TABLE IF NOT EXISTS skaz_npc_meetings(id INTEGER PRIMARY KEY AUTOINCREMENT,event_id INTEGER NOT NULL UNIQUE,npc_id TEXT NOT NULL,npc_name TEXT NOT NULL,scheduled_day INTEGER NOT NULL,location TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'waiting',last_checked_day INTEGER NOT NULL DEFAULT -1,created_at TEXT NOT NULL,resolved_at TEXT);
        CREATE INDEX IF NOT EXISTS idx_skaz_npc_events_status ON skaz_npc_events(status,day_index);
        CREATE TABLE IF NOT EXISTS skaz_npc_promises(id INTEGER PRIMARY KEY AUTOINCREMENT,npc_id TEXT NOT NULL,npc_name TEXT NOT NULL,event_id INTEGER,promise_text TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open',created_at TEXT NOT NULL,resolved_at TEXT);
        CREATE INDEX IF NOT EXISTS idx_skaz_npc_promises_status ON skaz_npc_promises(status,npc_id);
        CREATE TABLE IF NOT EXISTS skaz_npc_deeds(id INTEGER PRIMARY KEY AUTOINCREMENT,npc_id TEXT NOT NULL,npc_name TEXT NOT NULL,deed_type TEXT NOT NULL,description TEXT NOT NULL,trust_delta INTEGER NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS skaz_npc_debts(id INTEGER PRIMARY KEY AUTOINCREMENT,npc_id TEXT NOT NULL,npc_name TEXT NOT NULL,debtor TEXT NOT NULL CHECK(debtor IN ('skaz','npc')),description TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open',created_at TEXT NOT NULL,settled_at TEXT);
        CREATE INDEX IF NOT EXISTS idx_skaz_npc_deeds_npc ON skaz_npc_deeds(npc_id,id);
        CREATE INDEX IF NOT EXISTS idx_skaz_diary_chat ON skaz_diary(chat_id,id);
        CREATE TABLE IF NOT EXISTS memory_revisions(id INTEGER PRIMARY KEY AUTOINCREMENT,chat_id INTEGER NOT NULL,memory_json TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_memory_revisions_chat ON memory_revisions(chat_id,id);
        """)
        # Preserve old transcript rows, but seed receipts so Telegram replays cannot
        # create another copy of a message already present in the legacy database.
        c.execute(
            "INSERT OR IGNORE INTO telegram_message_receipts(chat_id,telegram_message_id) "
            "SELECT DISTINCT chat_id,telegram_message_id FROM messages WHERE telegram_message_id IS NOT NULL"
        )
        consent_columns = {row["name"] for row in c.execute("PRAGMA table_info(memory_consents)")}
        if "explicit" not in consent_columns:
            c.execute("ALTER TABLE memory_consents ADD COLUMN explicit INTEGER NOT NULL DEFAULT 0")
            # Older versions allowed disabling memory. The current bot uses automatic
            # memory for every participant, so migrate those legacy rows back to enabled.
            c.execute("UPDATE memory_consents SET enabled=1,explicit=0 WHERE enabled=0")
        if not consent_table_existed:
            # The owner confirmed that existing participants agreed to automatic memory.
            c.execute("UPDATE messages SET analysed=1")
        # Backfill only missing participants. Never overwrite an existing opt-out.
        c.execute(
            "INSERT OR IGNORE INTO memory_consents(chat_id,user_id,enabled,updated_at,explicit) "
            "SELECT chat_id,user_id,1,COALESCE(MIN(created_at),CURRENT_TIMESTAMP),0 "
            "FROM messages GROUP BY chat_id,user_id"
        )
    with connect() as c:
        message_columns = {row['name'] for row in c.execute('PRAGMA table_info(messages)')}
        if 'person_analysed' not in message_columns:
            c.execute("ALTER TABLE messages ADD COLUMN person_analysed INTEGER NOT NULL DEFAULT 0")
        person_columns = {row['name'] for row in c.execute('PRAGMA table_info(person_profiles)')}
        if 'group_profile' not in person_columns:
            c.execute("ALTER TABLE person_profiles ADD COLUMN group_profile TEXT NOT NULL DEFAULT ''")
        if 'continuity_json' not in person_columns:
            c.execute("ALTER TABLE person_profiles ADD COLUMN continuity_json TEXT NOT NULL DEFAULT '{}'")
        columns = {row['name'] for row in c.execute('PRAGMA table_info(skaz_npc_relationships)')}
        if 'trust' not in columns:
            c.execute('ALTER TABLE skaz_npc_relationships ADD COLUMN trust INTEGER NOT NULL DEFAULT 0')
        event_columns = {row['name'] for row in c.execute('PRAGMA table_info(skaz_npc_events)')}
        if 'location' not in event_columns:
            c.execute("ALTER TABLE skaz_npc_events ADD COLUMN location TEXT NOT NULL DEFAULT ''")
        diary_columns = {row['name'] for row in c.execute('PRAGMA table_info(skaz_diary)')}
        if 'user_id' not in diary_columns:
            c.execute("ALTER TABLE skaz_diary ADD COLUMN user_id INTEGER")
        c.execute("CREATE INDEX IF NOT EXISTS idx_skaz_diary_user ON skaz_diary(user_id,id)")
        artifact_columns = {row["name"] for row in c.execute("PRAGMA table_info(skaz_artifact_consultations)")}
        for column, declaration in (("decision_type", "TEXT NOT NULL DEFAULT 'undetermined'"),
                                    ("action_key", "TEXT NOT NULL DEFAULT 'observe'"),
                                    ("world_outcome", "TEXT NOT NULL DEFAULT ''"),
                                    ("action_applied_day", "INTEGER")):
            if column not in artifact_columns:
                c.execute(f"ALTER TABLE skaz_artifact_consultations ADD COLUMN {column} {declaration}")
        # FTS5 is optional: some Android/Termux SQLite builds omit the extension.
        # Keep the existing Python search as a fully supported fallback.
        global _MESSAGE_FTS5_AVAILABLE
        try:
            c.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING "
                "fts5(message, content='messages', content_rowid='id', tokenize='unicode61')"
            )
            c.executescript("""
                CREATE TRIGGER IF NOT EXISTS messages_fts_ai AFTER INSERT ON messages BEGIN
                    INSERT INTO messages_fts(rowid,message) VALUES(new.id,new.message);
                END;
                CREATE TRIGGER IF NOT EXISTS messages_fts_ad AFTER DELETE ON messages BEGIN
                    INSERT INTO messages_fts(messages_fts,rowid,message)
                    VALUES('delete',old.id,old.message);
                END;
                CREATE TRIGGER IF NOT EXISTS messages_fts_au AFTER UPDATE OF message ON messages BEGIN
                    INSERT INTO messages_fts(messages_fts,rowid,message)
                    VALUES('delete',old.id,old.message);
                    INSERT INTO messages_fts(rowid,message) VALUES(new.id,new.message);
                END;
            """)
            c.execute(
                "CREATE TABLE IF NOT EXISTS message_search_meta("
                "key TEXT PRIMARY KEY,value TEXT NOT NULL)"
            )
            ready = c.execute(
                "SELECT value FROM message_search_meta WHERE key='fts5_ready'"
            ).fetchone()
            if not ready or ready["value"] != "1":
                # A crash during first-time setup leaves no ready marker, so the
                # next startup safely rebuilds the external-content index.
                c.execute("INSERT INTO messages_fts(messages_fts) VALUES('rebuild')")
                c.execute(
                    "INSERT OR REPLACE INTO message_search_meta(key,value) VALUES('fts5_ready','1')"
                )
            _MESSAGE_FTS5_AVAILABLE = True
        except sqlite3.OperationalError:
            _MESSAGE_FTS5_AVAILABLE = False
    # Group history may contain sensitive volunteered details. On POSIX hosts
    # (including Termux), keep the SQLite database readable only by its owner.
    if os.name == "posix":
        try:
            DB.chmod(0o600)
        except OSError:
            pass


def set_memory_consent(chat, user, enabled, updated_at):
    """Compatibility shim: durable memory is enabled automatically and cannot be toggled off."""
    from datetime import datetime, timezone
    stamp = str(updated_at or datetime.now(timezone.utc).isoformat())
    with connect() as c:
        c.execute(
            "INSERT INTO memory_consents(chat_id,user_id,enabled,updated_at,explicit) VALUES(?,?,1,?,0) "
            "ON CONFLICT(chat_id,user_id) DO UPDATE SET "
            "enabled=1,updated_at=CASE WHEN memory_consents.enabled=0 THEN excluded.updated_at ELSE memory_consents.updated_at END,explicit=0",
            (int(chat), int(user), stamp),
        )


def enable_chat_memory_for_existing_members(chat, updated_at=None):
    """Ensure every participant already present in the archive has automatic memory enabled."""
    from datetime import datetime, timezone
    stamp = updated_at or datetime.now(timezone.utc).isoformat()
    with connect() as c:
        members = c.execute(
            "SELECT user_id,MIN(created_at) AS first_seen FROM messages WHERE chat_id=? GROUP BY user_id",
            (int(chat),),
        ).fetchall()
        for member in members:
            consent_since = member["first_seen"] or stamp
            c.execute(
                "INSERT INTO memory_consents(chat_id,user_id,enabled,updated_at,explicit) VALUES(?,?,1,?,0) "
                "ON CONFLICT(chat_id,user_id) DO UPDATE SET enabled=1,explicit=0",
                (int(chat), int(member["user_id"]), str(consent_since)),
            )
        return len(members)


def ensure_memory_default(chat, user, enabled=True, updated_at=None):
    """Keep durable conversation memory enabled automatically for every participant."""
    from datetime import datetime, timezone
    stamp = updated_at or datetime.now(timezone.utc).isoformat()
    with connect() as c:
        c.execute(
            "INSERT INTO memory_consents(chat_id,user_id,enabled,updated_at,explicit) VALUES(?,?,1,?,0) "
            "ON CONFLICT(chat_id,user_id) DO UPDATE SET "
            "enabled=1,explicit=0, "
            "updated_at=CASE WHEN memory_consents.enabled=0 THEN excluded.updated_at ELSE memory_consents.updated_at END",
            (int(chat), int(user), str(stamp)),
        )
    return True


def has_memory_consent(chat, user):
    """Return whether this participant's memory is enabled in this specific chat."""
    with connect() as c:
        row = c.execute(
            "SELECT enabled FROM memory_consents WHERE chat_id=? AND user_id=?",
            (int(chat), int(user)),
        ).fetchone()
    return bool(row and row["enabled"])


def get_person_messages(user, limit=80, only_unanalysed=False):
    """Read one person's opted-in/default-enabled messages across private and group chats."""
    with connect() as c:
        query = (
            "SELECT m.* FROM messages m JOIN memory_consents mc "
            "ON mc.chat_id=m.chat_id AND mc.user_id=m.user_id "
            "WHERE m.user_id=? AND mc.enabled=1 AND m.created_at>=mc.updated_at"
        )
        args = [int(user)]
        if only_unanalysed:
            query += " AND m.person_analysed=0"
        query += " ORDER BY m.id DESC LIMIT ?"
        args.append(max(1, min(int(limit), 300)))
        return [dict(row) for row in reversed(c.execute(query, args).fetchall())]


def count_person_unanalysed(user):
    with connect() as c:
        return c.execute(
            "SELECT COUNT(*) FROM messages m JOIN memory_consents mc "
            "ON mc.chat_id=m.chat_id AND mc.user_id=m.user_id "
            "WHERE m.user_id=? AND mc.enabled=1 AND m.created_at>=mc.updated_at AND m.person_analysed=0",
            (int(user),),
        ).fetchone()[0]


def get_users_with_pending_person_analysis(min_count=5, limit=100):
    """List users whose consented messages still need private-memory analysis."""
    threshold = max(1, int(min_count))
    bounded_limit = max(1, min(int(limit), 500))
    with connect() as c:
        rows = c.execute(
            "SELECT m.user_id,MIN(m.id) AS first_pending_id FROM messages m "
            "JOIN memory_consents mc ON mc.chat_id=m.chat_id AND mc.user_id=m.user_id "
            "WHERE mc.enabled=1 AND m.created_at>=mc.updated_at AND m.person_analysed=0 "
            "GROUP BY m.user_id HAVING COUNT(*)>=? ORDER BY first_pending_id LIMIT ?",
            (threshold, bounded_limit),
        ).fetchall()
    return [int(row["user_id"]) for row in rows]


def save_person_profile(user, display_name, profile, updated_at, group_profile="", continuity=None):
    encoded = json.dumps(continuity, ensure_ascii=False, sort_keys=True) if continuity is not None else None
    revision = json.dumps({
        "private_context": str(profile)[:8000],
        "group_context": str(group_profile)[:4000],
        "continuity": continuity,
    }, ensure_ascii=False, sort_keys=True) if continuity is not None else None
    with connect() as c:
        existing = c.execute(
            "SELECT profile,group_profile,continuity_json FROM person_profiles WHERE user_id=?", (int(user),)
        ).fetchone()
        previous = "{}"
        if existing:
            try:
                previous_continuity = json.loads(existing["continuity_json"] or "{}")
            except (TypeError, ValueError):
                previous_continuity = {}
            previous = json.dumps({
                "private_context": existing["profile"],
                "group_context": existing["group_profile"],
                "continuity": previous_continuity,
            }, ensure_ascii=False, sort_keys=True)
        if revision is not None and previous != revision:
            c.execute(
                "INSERT INTO person_memory_revisions(user_id,memory_json,created_at) VALUES(?,?,?)",
                (int(user), revision, str(updated_at)),
            )
        c.execute(
            "INSERT INTO person_profiles(user_id,display_name,profile,group_profile,updated_at,continuity_json) "
            "VALUES(?,?,?,?,?,COALESCE(?, '{}')) "
            "ON CONFLICT(user_id) DO UPDATE SET display_name=excluded.display_name,"
            "profile=excluded.profile,group_profile=excluded.group_profile,updated_at=excluded.updated_at,"
            "continuity_json=CASE WHEN ? IS NULL THEN person_profiles.continuity_json ELSE excluded.continuity_json END",
            (int(user), str(display_name)[:120], str(profile)[:8000],
             str(group_profile)[:4000], str(updated_at), encoded, encoded),
        )


def get_person_profile(user, for_group=False):
    column = "group_profile" if for_group else "profile"
    with connect() as c:
        row = c.execute(
            f"SELECT {column} AS profile FROM person_profiles WHERE user_id=?", (int(user),)
        ).fetchone()
    return row["profile"] if row and row["profile"] else None


def get_person_continuity(user):
    """Return structured personal continuity memory without exposing it across chat boundaries."""
    with connect() as c:
        row = c.execute(
            "SELECT continuity_json FROM person_profiles WHERE user_id=?", (int(user),)
        ).fetchone()
    if not row:
        return {}
    try:
        value = json.loads(row["continuity_json"] or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def get_person_memory_revision_count(user):
    with connect() as c:
        return c.execute(
            "SELECT COUNT(*) FROM person_memory_revisions WHERE user_id=?", (int(user),)
        ).fetchone()[0]


def get_person_memory_revisions(user, limit=30):
    with connect() as c:
        rows = c.execute(
            "SELECT memory_json,created_at FROM person_memory_revisions WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (int(user), max(1, min(int(limit), 100))),
        ).fetchall()
    result = []
    for row in reversed(rows):
        try:
            memory = json.loads(row["memory_json"] or "{}")
        except (TypeError, ValueError):
            continue
        if isinstance(memory, dict):
            result.append({"memory": memory, "created_at": row["created_at"]})
    return result


def mark_person_messages_analysed(user, message_ids=None):
    """Mark only the batch actually summarized; None retains the legacy all-pending behavior."""
    with connect() as c:
        query = (
            "UPDATE messages SET person_analysed=1 WHERE user_id=? AND EXISTS ("
            "SELECT 1 FROM memory_consents mc WHERE mc.chat_id=messages.chat_id "
            "AND mc.user_id=messages.user_id AND mc.enabled=1 "
            "AND messages.created_at>=mc.updated_at)"
        )
        args = [int(user)]
        if message_ids is not None:
            ids = list(dict.fromkeys(int(value) for value in message_ids))
            if not ids:
                return 0
            query += " AND id IN (" + ",".join("?" for _ in ids) + ")"
            args.extend(ids)
        cursor = c.execute(query, args)
        return cursor.rowcount


def forget_person_data(user):
    """Delete one person's source messages and cross-chat profile from every conversation."""
    with connect() as c:
        chats = [row[0] for row in c.execute(
            "SELECT DISTINCT chat_id FROM messages WHERE user_id=?", (int(user),)
        ).fetchall()]
        count = c.execute("SELECT COUNT(*) FROM messages WHERE user_id=?", (int(user),)).fetchone()[0]
        c.execute("DELETE FROM messages WHERE user_id=?", (int(user),))
        c.execute("DELETE FROM memory_consents WHERE user_id=?", (int(user),))
        from datetime import datetime, timezone
        stamp = datetime.now(timezone.utc).isoformat()
        # Deletion removes existing records; future messages start a fresh memory history.
        # It does not create a permanent opt-out switch.
        c.execute("DELETE FROM person_profiles WHERE user_id=?", (int(user),))
        c.execute("DELETE FROM person_memory_revisions WHERE user_id=?", (int(user),))
        c.execute("DELETE FROM skaz_artifact_consultations WHERE user_id=?", (int(user),))
        c.execute("DELETE FROM user_preferences WHERE user_id=?", (int(user),))
        for chat in chats:
            c.execute("DELETE FROM profiles WHERE chat_id=?", (chat,))
            c.execute("DELETE FROM group_memory WHERE chat_id=?", (chat,))
            c.execute("DELETE FROM memory_revisions WHERE chat_id=?", (chat,))
            c.execute("DELETE FROM group_lore WHERE chat_id=?", (chat,))
            c.execute("UPDATE messages SET analysed=0 WHERE chat_id=?", (chat,))
        return count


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
    """Persist one Telegram message once, even if Telegram replays its update."""
    with connect() as c:
        if msg_id is not None:
            receipt = c.execute(
                "INSERT OR IGNORE INTO telegram_message_receipts(chat_id,telegram_message_id) VALUES(?,?)",
                (int(chat), int(msg_id)),
            )
            if receipt.rowcount == 0:
                return False
        c.execute(
            "INSERT INTO messages(chat_id,user_id,display_name,message,telegram_message_id,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (chat, user, name, message, msg_id, created),
        )
    return True


def get_chat_archive_last_upload(chat):
    with connect() as c:
        row = c.execute(
            "SELECT last_upload_epoch FROM chat_archive_sync WHERE chat_id=?",
            (int(chat),),
        ).fetchone()
    return float(row["last_upload_epoch"]) if row else 0.0


def set_chat_archive_last_upload(chat, epoch=None):
    stamp = float(epoch if epoch is not None else time.time())
    with connect() as c:
        c.execute(
            "INSERT INTO chat_archive_sync(chat_id,last_upload_epoch) VALUES(?,?) "
            "ON CONFLICT(chat_id) DO UPDATE SET last_upload_epoch=excluded.last_upload_epoch",
            (int(chat), stamp),
        )
    return stamp


def get_chat_archive_records(chat, limit=100000):
    """Return one chronological transcript for this chat without exporting Telegram IDs."""
    bounded = max(1, min(int(limit), 100000))
    with connect() as c:
        user_rows = c.execute(
            "SELECT m.display_name,m.message,m.created_at FROM messages m "
            "JOIN memory_consents mc ON mc.chat_id=m.chat_id AND mc.user_id=m.user_id "
            "WHERE m.chat_id=? AND mc.enabled=1 AND m.created_at>=mc.updated_at "
            "ORDER BY m.id DESC LIMIT ?",
            (int(chat), bounded),
        ).fetchall()
        reply_rows = c.execute(
            "SELECT d.reply,d.created_at FROM skaz_diary d WHERE d.chat_id=? AND "
            "(d.user_id IS NULL OR EXISTS (SELECT 1 FROM memory_consents mc "
            "WHERE mc.chat_id=d.chat_id AND mc.user_id=d.user_id AND mc.enabled=1 "
            "AND d.created_at>=mc.updated_at)) ORDER BY d.id DESC LIMIT ?",
            (int(chat), bounded),
        ).fetchall()
    records = [
        {"role": "user", "speaker": row["display_name"] or "Собеседник",
         "time": row["created_at"] or "", "text": row["message"] or "", "_order": 0}
        for row in user_rows
    ]
    records.extend(
        {"role": "assistant", "speaker": "Сказ",
         "time": row["created_at"] or "", "text": row["reply"] or "", "_order": 1}
        for row in reply_rows
    )
    records.sort(key=lambda item: (item["time"], item["_order"]))
    for item in records:
        item.pop("_order", None)
    return records[-bounded:]


def get_recent_messages(chat, limit=100, only_unanalysed=False):
    with connect() as c:
        q = ("SELECT * FROM messages WHERE chat_id=? AND EXISTS ("
             "SELECT 1 FROM memory_consents mc WHERE mc.chat_id=messages.chat_id "
             "AND mc.user_id=messages.user_id AND mc.enabled=1 "
             "AND messages.created_at>=mc.updated_at)")
        args = [chat]
        if only_unanalysed:
            q += " AND analysed=0"
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in reversed(c.execute(q, args).fetchall())]


def count_unanalysed(chat):
    with connect() as c:
        return c.execute(
            "SELECT COUNT(*) FROM messages WHERE chat_id=? AND analysed=0 AND EXISTS ("
            "SELECT 1 FROM memory_consents mc WHERE mc.chat_id=messages.chat_id "
            "AND mc.user_id=messages.user_id AND mc.enabled=1 "
            "AND messages.created_at>=mc.updated_at)", (chat,)
        ).fetchone()[0]



def get_chats_with_pending_analysis(min_count=30, limit=100):
    """List chats with enough consented, unanalysed messages for a memory pass."""
    threshold = max(1, int(min_count))
    bounded_limit = max(1, min(int(limit), 500))
    with connect() as c:
        rows = c.execute(
            "SELECT m.chat_id,MIN(m.id) AS first_pending_id FROM messages m "
            "WHERE m.analysed=0 AND EXISTS ("
            "SELECT 1 FROM memory_consents mc WHERE mc.chat_id=m.chat_id "
            "AND mc.user_id=m.user_id AND mc.enabled=1 "
            "AND m.created_at>=mc.updated_at) "
            "GROUP BY m.chat_id HAVING COUNT(*)>=? ORDER BY first_pending_id LIMIT ?",
            (threshold, bounded_limit),
        ).fetchall()
    return [int(row["chat_id"]) for row in rows]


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
            c.execute(
                "INSERT OR IGNORE INTO telegram_message_receipts(chat_id,telegram_message_id) VALUES(?,?)",
                (int(chat), msg_id),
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
    """Search opted-in local messages with FTS5, falling back without native extensions."""
    terms = _search_tokens(query)
    if not terms:
        return []
    bounded_limit = max(1, min(int(limit), 20))
    with connect() as c:
        if _MESSAGE_FTS5_AVAILABLE:
            # Prefix matching keeps Russian suffix normalization useful without a stemmer.
            match_query = " OR ".join(f'"{term}"*' for term in terms)
            try:
                rows = c.execute(
                    "SELECT m.* FROM messages_fts "
                    "JOIN messages m ON m.id=messages_fts.rowid "
                    "WHERE messages_fts MATCH ? AND m.chat_id=? AND EXISTS ("
                    "SELECT 1 FROM memory_consents mc WHERE mc.chat_id=m.chat_id "
                    "AND mc.user_id=m.user_id AND mc.enabled=1 "
                    "AND m.created_at>=mc.updated_at) "
                    "ORDER BY bm25(messages_fts),m.id DESC LIMIT ?",
                    (match_query, int(chat), bounded_limit),
                ).fetchall()
                return [dict(row) for row in rows]
            except sqlite3.OperationalError:
                # A partially upgraded/unsupported SQLite build must never break replies.
                pass
        ranked = []
        cursor = c.execute(
            "SELECT * FROM messages WHERE chat_id=? AND EXISTS ("
            "SELECT 1 FROM memory_consents mc WHERE mc.chat_id=messages.chat_id "
            "AND mc.user_id=messages.user_id AND mc.enabled=1 "
            "AND messages.created_at>=mc.updated_at) ORDER BY id DESC",
            (int(chat),),
        )
        for row in cursor:
            message = row["message"].casefold()
            score = sum(message.count(term) for term in terms)
            if score:
                ranked.append((score, row["id"], dict(row)))
        ranked.sort(key=lambda item: (-item[0], -item[1]))
        return [item[2] for item in ranked[:bounded_limit]]


def get_group_memory(chat):
    import json
    empty = {key: [] for key in ("events", "running_jokes", "shared_facts", "open_threads", "participant_facts", "relationships", "preferences", "personal_context")}
    with connect() as c:
        row = c.execute(
            "SELECT memory_json FROM group_memory WHERE chat_id=?", (chat,)
        ).fetchone()
    if not row:
        return empty
    try:
        value = json.loads(row["memory_json"])
    except (TypeError, ValueError):
        return empty
    if not isinstance(value, dict):
        return empty
    return {key: value.get(key, []) if isinstance(value.get(key, []), list) else [] for key in empty}


def save_group_memory(chat, memory, updated_at):
    """Save a snapshot and retain prior versions whenever memory actually changes."""
    import json
    encoded = json.dumps(memory, ensure_ascii=False, sort_keys=True)
    with connect() as c:
        row = c.execute(
            "SELECT memory_json FROM group_memory WHERE chat_id=?", (chat,)
        ).fetchone()
        if row is None or row["memory_json"] != encoded:
            c.execute(
                "INSERT INTO memory_revisions(chat_id,memory_json,created_at) VALUES(?,?,?)",
                (chat, encoded, updated_at),
            )
        c.execute(
            "INSERT INTO group_memory(chat_id,memory_json,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(chat_id) DO UPDATE SET "
            "memory_json=excluded.memory_json,updated_at=excluded.updated_at",
            (chat, encoded, updated_at),
        )


def get_messages_by_telegram_ids(chat, telegram_ids):
    """Fetch source messages referenced by structured-memory evidence IDs."""
    ids = list(dict.fromkeys(int(x) for x in telegram_ids if str(x).isdigit()))[:100]
    if not ids:
        return []
    result = []
    with connect() as c:
        for offset in range(0, len(ids), 80):
            batch = ids[offset:offset + 80]
            placeholders = ",".join("?" for _ in batch)
            rows = c.execute(
                f"SELECT * FROM messages WHERE chat_id=? AND telegram_message_id IN ({placeholders}) "
                "AND EXISTS (SELECT 1 FROM memory_consents mc WHERE mc.chat_id=messages.chat_id "
                "AND mc.user_id=messages.user_id AND mc.enabled=1 "
                "AND messages.created_at>=mc.updated_at)",
                [chat, *batch],
            ).fetchall()
            result.extend(dict(row) for row in rows)
    by_id = {row["telegram_message_id"]: row for row in result}
    return [by_id[mid] for mid in ids if mid in by_id]


def get_memory_revision_count(chat):
    with connect() as c:
        return c.execute(
            "SELECT COUNT(*) FROM memory_revisions WHERE chat_id=?", (chat,)
        ).fetchone()[0]


def forget_user_data(chat, user):
    """Remove a member's messages and invalidate all derived group records."""
    with connect() as c:
        count = c.execute(
            "SELECT COUNT(*) FROM messages WHERE chat_id=? AND user_id=?",
            (chat, user),
        ).fetchone()[0]
        c.execute("DELETE FROM messages WHERE chat_id=? AND user_id=?", (chat, user))
        c.execute("DELETE FROM memory_consents WHERE chat_id=? AND user_id=?", (chat, user))
        # Other portraits may indirectly reference the member being forgotten.
        # Clear all portraits; they can be rebuilt from remaining messages.
        c.execute("DELETE FROM profiles WHERE chat_id=?", (chat,))
        c.execute("DELETE FROM group_memory WHERE chat_id=?", (chat,))
        # Revision snapshots can contain the same personal facts as current memory.
        c.execute("DELETE FROM memory_revisions WHERE chat_id=?", (chat,))
        c.execute("DELETE FROM group_lore WHERE chat_id=?", (chat,))
        # Rebuild summaries only from remaining source messages so deleted
        # messages do not survive solely inside a derived summary.
        c.execute("UPDATE messages SET analysed=0 WHERE chat_id=?", (chat,))
        return count


def save_skaz_life_ledger(day_index, entries, created_at):
    """Persist one immutable daily record of Skaz's own verified life events."""
    day = int(day_index)
    if day < 0:
        raise ValueError("day_index must be non-negative")
    clean = []
    for item in list(entries or [])[:20]:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind") or "event")[:40]
        summary = " ".join(str(item.get("summary") or "").split())[:700]
        if summary:
            clean.append({"kind": kind, "summary": summary})
    payload = json.dumps(clean, ensure_ascii=False, separators=(",", ":"))
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO skaz_life_ledger(day_index,entries_json,created_at) VALUES(?,?,?)",
            (day, payload, str(created_at)),
        )
        row = c.execute(
            "SELECT day_index,entries_json,created_at FROM skaz_life_ledger WHERE day_index=?",
            (day,),
        ).fetchone()
    return {"day_index": row["day_index"], "entries": json.loads(row["entries_json"]),
            "created_at": row["created_at"]} if row else None


def get_skaz_life_ledger(day_index=None, limit=12):
    query = "SELECT day_index,entries_json,created_at FROM skaz_life_ledger"
    args = []
    if day_index is not None:
        query += " WHERE day_index<=?"
        args.append(int(day_index))
    query += " ORDER BY day_index DESC LIMIT ?"
    args.append(max(1, min(int(limit), 60)))
    with connect() as c:
        _ensure_skaz_creative_story_tables(c)
        rows = c.execute(query, args).fetchall()
    return [
        {"day_index": row["day_index"], "entries": json.loads(row["entries_json"]),
         "created_at": row["created_at"]}
        for row in reversed(rows)
    ]


def _ensure_skaz_creative_story_tables(connection):
    """Create the small creative-life schema lazily for tests and rolling upgrades."""
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS skaz_creative_story_state(
            story_id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'available' CHECK(status IN ('available','active','completed')),
            next_scene_id TEXT,
            last_day INTEGER,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS skaz_creative_story_events(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            story_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            choice_id TEXT NOT NULL,
            summary TEXT NOT NULL,
            next_scene_id TEXT,
            day_index INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(story_id,scene_id,day_index)
        );
        CREATE INDEX IF NOT EXISTS idx_skaz_creative_events_day
        ON skaz_creative_story_events(day_index,id);
        CREATE TABLE IF NOT EXISTS skaz_creative_story_npc_effects(
            story_id TEXT NOT NULL,
            scene_id TEXT NOT NULL,
            day_index INTEGER NOT NULL,
            npc_id TEXT NOT NULL,
            npc_name TEXT NOT NULL,
            location TEXT NOT NULL,
            summary TEXT NOT NULL,
            relationship_effect_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY(story_id,scene_id,day_index,npc_id)
        );
        CREATE INDEX IF NOT EXISTS idx_skaz_creative_npc_history
        ON skaz_creative_story_npc_effects(npc_id,day_index);
        CREATE TABLE IF NOT EXISTS skaz_creative_world_events(
            story_id TEXT NOT NULL,
            event_id TEXT NOT NULL,
            day_index INTEGER NOT NULL,
            summary TEXT NOT NULL,
            participants_json TEXT NOT NULL DEFAULT '[]',
            reveal_scene_id TEXT,
            heard_day INTEGER,
            created_at TEXT NOT NULL,
            PRIMARY KEY(story_id,event_id)
        );
        CREATE INDEX IF NOT EXISTS idx_skaz_creative_world_reveal
        ON skaz_creative_world_events(story_id,reveal_scene_id,heard_day,day_index);
    """)


def get_skaz_creative_story_states():
    """Return durable progress for authored creative-life stories."""
    with connect() as c:
        _ensure_skaz_creative_story_tables(c)
        rows = c.execute(
            "SELECT story_id,status,next_scene_id,last_day,updated_at "
            "FROM skaz_creative_story_state ORDER BY story_id"
        ).fetchall()
    return [dict(row) for row in rows]


def get_skaz_creative_story_events(story_id=None, limit=30):
    query = (
        "SELECT id,story_id,scene_id,choice_id,summary,next_scene_id,day_index,created_at "
        "FROM skaz_creative_story_events"
    )
    args = []
    if story_id:
        query += " WHERE story_id=?"
        args.append(str(story_id))
    query += " ORDER BY id DESC LIMIT ?"
    args.append(max(1, min(int(limit), 100)))
    with connect() as c:
        rows = c.execute(query, args).fetchall()
    return [dict(row) for row in reversed(rows)]


def get_skaz_creative_world_events(story_id=None, reveal_scene_id=None,
                                      include_heard=False, limit=100):
    """Return offscreen world events separately from Skaz's personal memories."""
    query = (
        "SELECT story_id,event_id,day_index,summary,participants_json,"
        "reveal_scene_id,heard_day,created_at FROM skaz_creative_world_events"
    )
    clauses = []
    args = []
    if story_id:
        clauses.append("story_id=?")
        args.append(str(story_id))
    if reveal_scene_id is not None:
        clauses.append("reveal_scene_id=?")
        args.append(str(reveal_scene_id))
    if not include_heard:
        clauses.append("heard_day IS NULL")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY day_index,event_id LIMIT ?"
    args.append(max(1, min(int(limit), 500)))
    with connect() as db:
        _ensure_skaz_creative_story_tables(db)
        rows = db.execute(query, args).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        try:
            item["participants"] = json.loads(item.pop("participants_json") or "[]")
        except (TypeError, ValueError):
            item["participants"] = []
        result.append(item)
    return result


def record_skaz_creative_world_event(story_id, event_id, day_index, summary,
                                     participants, reveal_scene_id, created_at):
    """Persist an NPC-only event without inserting it into Skaz's personal diary."""
    story_id = str(story_id or "").strip()[:100]
    event_id = str(event_id or "").strip()[:100]
    summary = " ".join(str(summary or "").split())[:700]
    day = int(day_index)
    reveal_scene = str(reveal_scene_id or "").strip()[:100] or None
    if not story_id or not event_id or not summary or day < 0:
        return None
    safe_participants = []
    for item in participants or []:
        if isinstance(item, dict) and item.get("id") and item.get("name"):
            safe_participants.append({
                "id": str(item["id"])[:100],
                "name": str(item["name"])[:120],
            })
    with connect() as db:
        _ensure_skaz_creative_story_tables(db)
        cursor = db.execute(
            "INSERT OR IGNORE INTO skaz_creative_world_events"
            "(story_id,event_id,day_index,summary,participants_json,reveal_scene_id,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (story_id,event_id,day,summary,
             json.dumps(safe_participants,ensure_ascii=False),reveal_scene,str(created_at)),
        )
        created = cursor.rowcount == 1
        row = db.execute(
            "SELECT story_id,event_id,day_index,summary,participants_json,"
            "reveal_scene_id,heard_day,created_at FROM skaz_creative_world_events "
            "WHERE story_id=? AND event_id=?",
            (story_id,event_id),
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["created"] = created
    return result


def record_skaz_creative_story_event(story_id, scene_id, choice_id, summary,
                                     next_scene_id, day_index, created_at,
                                     participants=None, heard_offscreen_event_ids=None):
    """Commit one authored story choice and its chronicle entry exactly once."""
    story_id = str(story_id)[:100]
    scene_id = str(scene_id)[:100]
    choice_id = str(choice_id)[:100]
    summary = " ".join(str(summary or "").split())[:700]
    day = int(day_index)
    if not all((story_id, scene_id, choice_id, summary)) or day < 0:
        return None
    next_scene = str(next_scene_id)[:100] if next_scene_id else None
    with connect() as c:
        _ensure_skaz_creative_story_tables(c)
        c.execute("BEGIN IMMEDIATE")
        cursor = c.execute(
            "INSERT OR IGNORE INTO skaz_creative_story_events"
            "(story_id,scene_id,choice_id,summary,next_scene_id,day_index,created_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (story_id, scene_id, choice_id, summary, next_scene, day, str(created_at)),
        )
        created = cursor.rowcount == 1
        row = c.execute(
            "SELECT id,story_id,scene_id,choice_id,summary,next_scene_id,day_index,created_at "
            "FROM skaz_creative_story_events WHERE story_id=? AND scene_id=? AND day_index=?",
            (story_id, scene_id, day),
        ).fetchone()
        if created:
            status = "active" if next_scene else "completed"
            c.execute(
                "INSERT INTO skaz_creative_story_state"
                "(story_id,status,next_scene_id,last_day,updated_at) VALUES(?,?,?,?,?) "
                "ON CONFLICT(story_id) DO UPDATE SET status=excluded.status,"
                "next_scene_id=excluded.next_scene_id,last_day=excluded.last_day,"
                "updated_at=excluded.updated_at",
                (story_id, status, next_scene, day, str(created_at)),
            )
            _append_skaz_life_ledger_entry(
                c, day, "creative_story", summary, str(created_at)
            )
            for participant in participants or []:
                if not isinstance(participant, dict):
                    continue
                npc_id = str(participant.get("id") or "").strip()
                npc_name = str(participant.get("name") or "").strip()
                if not npc_id or not npc_name:
                    continue
                location = str(participant.get("location") or "место из творческой истории")
                effect = participant.get("relationship_effect")
                effect = effect if isinstance(effect, dict) else {"trust_delta": 0}
                effect_json = json.dumps(effect, ensure_ascii=False, sort_keys=True)
                participant_cursor = c.execute(
                    "INSERT OR IGNORE INTO skaz_creative_story_npc_effects"
                    "(story_id,scene_id,day_index,npc_id,npc_name,location,summary,"
                    "relationship_effect_json,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (story_id, scene_id, day, npc_id, npc_name, location, summary,
                     effect_json, str(created_at)),
                )
                if participant_cursor.rowcount:
                    c.execute(
                        "INSERT INTO skaz_npc_relationships"
                        "(npc_id,npc_name,encounters,first_day,last_day,last_location,bond,trust) "
                        "VALUES(?,?,1,?,?,?,?,0) ON CONFLICT(npc_id) DO UPDATE SET "
                        "npc_name=excluded.npc_name,encounters=skaz_npc_relationships.encounters+1,"
                        "last_day=excluded.last_day,last_location=excluded.last_location,"
                        "bond=skaz_npc_relationships.bond",
                        (npc_id, npc_name, day, day, location, "знакомые"),
                    )
                    try:
                        trust_delta = int(effect.get("trust_delta", 0) or 0)
                    except (TypeError, ValueError):
                        trust_delta = 0
                    trust_delta = max(-5, min(5, trust_delta))
                    bond = str(effect.get("bond") or "").strip()[:80]
                    allowed_bonds = {
                        "знакомые", "постепенно сближаются", "приятели",
                        "друзья", "держат дистанцию", "напряжённые отношения", "в ссоре",
                    }
                    if bond not in allowed_bonds:
                        bond = ""
                    c.execute(
                        "UPDATE skaz_npc_relationships SET trust=MAX(-100,MIN(100,trust+?)),"
                        "bond=CASE WHEN ?='' THEN bond ELSE ? END WHERE npc_id=?",
                        (trust_delta, bond, bond, npc_id),
                    )
        for event_id in sorted({str(value)[:100] for value in (heard_offscreen_event_ids or []) if str(value).strip()}):
            offscreen = c.execute(
                "SELECT summary,participants_json FROM skaz_creative_world_events "
                "WHERE story_id=? AND event_id=? AND heard_day IS NULL",
                (story_id,event_id),
            ).fetchone()
            if offscreen:
                updated = c.execute(
                    "UPDATE skaz_creative_world_events SET heard_day=? "
                    "WHERE story_id=? AND event_id=? AND heard_day IS NULL",
                    (day,story_id,event_id),
                )
                if updated.rowcount:
                    try:
                        sources = json.loads(offscreen["participants_json"] or "[]")
                    except (TypeError, ValueError):
                        sources = []
                    source_names = ", ".join(
                        str(item.get("name")) for item in sources
                        if isinstance(item,dict) and item.get("name")
                    )
                    source_label = f" от {source_names}" if source_names else ""
                    _append_skaz_life_ledger_entry(
                        c, day, "heard_offscreen_story",
                        f"Сказ узнал{source_label}: {offscreen['summary']}", str(created_at)
                    )
    result = dict(row) if row else None
    if result is not None:
        result["created"] = created
    return result


def _append_skaz_life_ledger_entry(connection, day_index, kind, summary, created_at):
    """Append one durable consequence to the immutable daily ledger, idempotently.

    Call inside the same SQLite transaction as the state transition it records.
    """
    day = max(0, int(day_index))
    entry = {
        "kind": str(kind or "consequence")[:40],
        "summary": " ".join(str(summary or "").split())[:700],
    }
    if not entry["summary"]:
        return False
    row = connection.execute(
        "SELECT entries_json FROM skaz_life_ledger WHERE day_index=?", (day,)
    ).fetchone()
    if row:
        try:
            entries = json.loads(row["entries_json"])
        except (TypeError, ValueError):
            entries = []
        if not isinstance(entries, list):
            entries = []
        if entry in entries:
            return False
        entries.append(entry)
        connection.execute(
            "UPDATE skaz_life_ledger SET entries_json=? WHERE day_index=?",
            (json.dumps(entries, ensure_ascii=False, separators=(",", ":")), day),
        )
    else:
        connection.execute(
            "INSERT INTO skaz_life_ledger(day_index,entries_json,created_at) VALUES(?,?,?)",
            (day, json.dumps([entry], ensure_ascii=False, separators=(",", ":")),
             str(created_at)),
        )
    return True


def _latest_skaz_life_day(connection):
    row = connection.execute("SELECT MAX(day_index) AS day_index FROM skaz_life_ledger").fetchone()
    return int(row["day_index"]) if row and row["day_index"] is not None else 0


def save_skaz_diary(chat, reply, created_at, limit=None, user_id=None):
    """Persist a bot reply; user_id links replies addressed to a person across chats."""
    if not reply or not str(reply).strip():
        return
    with connect() as c:
        c.execute(
            "INSERT INTO skaz_diary(chat_id,user_id,reply,created_at) VALUES(?,?,?,?)",
            (int(chat), int(user_id) if user_id is not None else None,
             str(reply)[:4000], str(created_at)),
        )


def get_person_skaz_replies(user_id, limit=40):
    """Return Skaz replies addressed to one person across opted-in private and group chats."""
    with connect() as c:
        rows = c.execute(
            "SELECT d.id,d.chat_id,d.reply,d.created_at FROM skaz_diary d "
            "JOIN memory_consents mc ON mc.chat_id=d.chat_id "
            "AND mc.user_id=d.user_id AND mc.enabled=1 "
            "WHERE d.user_id=? AND d.created_at>=mc.updated_at "
            "ORDER BY d.id DESC LIMIT ?",
            (int(user_id), max(1, min(int(limit), 200))),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def get_chat_diary(chat, limit=100000):
    """Return every saved Skaz reply in this chat, regardless of which participant triggered it."""
    with connect() as c:
        rows = c.execute(
            "SELECT reply,created_at FROM skaz_diary WHERE chat_id=? ORDER BY id DESC LIMIT ?",
            (int(chat), max(1, min(int(limit), 100000))),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def get_skaz_diary(chat, limit=8, user_id=None):
    """Return bot replies only from the current user's opted-in memory period."""
    owner_id = int(chat if user_id is None else user_id)
    with connect() as c:
        rows = c.execute(
            "SELECT d.reply,d.created_at FROM skaz_diary d "
            "JOIN memory_consents mc ON mc.chat_id=d.chat_id "
            "AND mc.user_id=? AND mc.enabled=1 "
            "WHERE d.chat_id=? AND d.created_at>=mc.updated_at ORDER BY d.id DESC LIMIT ?",
            (owner_id, chat, max(1, min(int(limit), 10000))),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def get_skaz_world_state(state_key="main"):
    """Return the single shared fictional-world clock anchor, independent of chat memory."""
    import json
    with connect() as c:
        row = c.execute(
            "SELECT state_json FROM skaz_world_state WHERE state_key=?", (state_key,)
        ).fetchone()
    if not row:
        return None
    try:
        value = json.loads(row["state_json"])
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def save_skaz_world_state(state, updated_at, state_key="main"):
    """Persist simulation metadata globally; never store participant/group facts here."""
    import json
    encoded = json.dumps(state, ensure_ascii=False, sort_keys=True)
    with connect() as c:
        c.execute(
            "INSERT INTO skaz_world_state(state_key,state_json,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(state_key) DO UPDATE SET "
            "state_json=excluded.state_json,updated_at=excluded.updated_at",
            (state_key, encoded, str(updated_at)),
        )



def get_skaz_adventure(day_index):
    """Return the immutable personal adventure recorded for one simulated day."""
    import json
    with connect() as c:
        row = c.execute(
            "SELECT event_json FROM skaz_adventures WHERE day_index=?", (int(day_index),)
        ).fetchone()
    if not row:
        return None
    try:
        value = json.loads(row["event_json"])
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def save_skaz_adventure(day_index, event, created_at):
    """Insert a daily adventure once; a later call never rewrites yesterday."""
    import json
    encoded = json.dumps(event, ensure_ascii=False, sort_keys=True)
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO skaz_adventures(day_index,event_json,created_at) VALUES(?,?,?)",
            (int(day_index), encoded, str(created_at)),
        )
        row = c.execute(
            "SELECT event_json FROM skaz_adventures WHERE day_index=?", (int(day_index),)
        ).fetchone()
    return json.loads(row["event_json"])


def get_skaz_shop_state():
    """Read the bot-only purse and purchased goods, independent of group memory."""
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO skaz_shop_wallet(wallet_id,coins) VALUES('skaz',12)"
        )
        coins = c.execute(
            "SELECT coins FROM skaz_shop_wallet WHERE wallet_id='skaz'"
        ).fetchone()[0]
        rows = c.execute(
            "SELECT item_id,quantity FROM skaz_shop_inventory WHERE quantity>0 ORDER BY item_id"
        ).fetchall()
    return {"coins": coins, "inventory": {r["item_id"]: r["quantity"] for r in rows}}


def buy_skaz_shop_item(item_id, item_name, quantity, unit_price, created_at):
    """Atomically debit the fictional purse and add an item to Skaz's own inventory."""
    quantity = max(1, min(int(quantity), 10))
    unit_price = max(0, int(unit_price))
    total = quantity * unit_price
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO skaz_shop_wallet(wallet_id,coins) VALUES('skaz',12)"
        )
        row = c.execute(
            "SELECT coins FROM skaz_shop_wallet WHERE wallet_id='skaz'"
        ).fetchone()
        if row["coins"] < total:
            return {"ok": False, "coins": row["coins"], "needed": total}
        c.execute(
            "UPDATE skaz_shop_wallet SET coins=coins-? WHERE wallet_id='skaz'",
            (total,),
        )
        c.execute(
            "INSERT INTO skaz_shop_inventory(item_id,quantity) VALUES(?,?) "
            "ON CONFLICT(item_id) DO UPDATE SET quantity=quantity+excluded.quantity",
            (item_id, quantity),
        )
        c.execute(
            "INSERT INTO skaz_shop_purchases(item_id,item_name,quantity,unit_price,total_price,created_at) "
            "VALUES(?,?,?,?,?,?)",
            (item_id, item_name, quantity, unit_price, total, str(created_at)),
        )
        remaining = row["coins"] - total
    return {"ok": True, "coins": remaining, "total": total, "quantity": quantity,
            "item_id": item_id, "item_name": item_name}


def get_skaz_shop_visit(day_index):
    import json
    with connect() as c:
        row=c.execute("SELECT scene_json FROM skaz_shop_visits WHERE day_index=?",(int(day_index),)).fetchone()
    if not row:return None
    try:value=json.loads(row["scene_json"])
    except (TypeError,ValueError):return None
    return value if isinstance(value,dict) else None

def save_skaz_shop_visit(day_index,scene,created_at):
    import json
    encoded=json.dumps(scene,ensure_ascii=False,sort_keys=True)
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO skaz_shop_visits(day_index,attendant,scene_json,created_at) VALUES(?,?,?,?)",
          (int(day_index),str(scene.get("attendant","closed")),encoded,str(created_at)))
        row=c.execute("SELECT scene_json FROM skaz_shop_visits WHERE day_index=?",(int(day_index),)).fetchone()
    return json.loads(row["scene_json"])


def get_skaz_npc_encounter(day_index):
    """Read the one encounter recorded for a simulated day, without mutating life."""
    with connect() as c:
        row = c.execute(
            "SELECT day_index,npc_id,npc_name,location,scene,created_at "
            "FROM skaz_npc_encounters WHERE day_index=?",
            (int(day_index),),
        ).fetchone()
    return dict(row) if row else None


def _record_skaz_npc_encounter_with_connection(c, day_index, npc_id, npc_name,
                                                   location, scene, created_at,
                                                   relationship_effect=None):
    """Connection-level encounter writer shared by normal and creative events."""
    cursor = c.execute(
        "INSERT OR IGNORE INTO skaz_npc_encounters"
        "(day_index,npc_id,npc_name,location,scene,created_at) VALUES(?,?,?,?,?,?)",
        (int(day_index), str(npc_id), str(npc_name), str(location), str(scene), str(created_at)),
    )
    if cursor.rowcount:
        c.execute(
            "INSERT INTO skaz_npc_relationships"
            "(npc_id,npc_name,encounters,first_day,last_day,last_location,bond,trust) "
            "VALUES(?,?,1,?,?,?,?,0) ON CONFLICT(npc_id) DO UPDATE SET "
            "npc_name=excluded.npc_name,encounters=skaz_npc_relationships.encounters+1,"
            "last_day=excluded.last_day,last_location=excluded.last_location,"
            "bond=skaz_npc_relationships.bond",
            (str(npc_id), str(npc_name), int(day_index), int(day_index), str(location), "знакомые"),
        )
        if isinstance(relationship_effect, dict):
            try:
                trust_delta = int(relationship_effect.get("trust_delta", 0) or 0)
            except (TypeError, ValueError):
                trust_delta = 0
            trust_delta = max(-5, min(5, trust_delta))
            bond = str(relationship_effect.get("bond") or "").strip()[:80]
            allowed_bonds = {
                "знакомые", "постепенно сближаются", "приятели",
                "друзья", "держат дистанцию", "напряжённые отношения", "в ссоре",
            }
            if bond not in allowed_bonds:
                bond = ""
            c.execute(
                "UPDATE skaz_npc_relationships SET trust=MAX(-100,MIN(100,trust+?)),"
                "bond=CASE WHEN ?='' THEN bond ELSE ? END WHERE npc_id=?",
                (trust_delta, bond, bond, str(npc_id)),
            )
        else:
            count = c.execute(
                "SELECT encounters FROM skaz_npc_relationships WHERE npc_id=?",
                (str(npc_id),),
            ).fetchone()["encounters"]
            bond = "приятели" if count >= 5 else ("постепенно сближаются" if count >= 3 else "знакомые")
            c.execute(
                "UPDATE skaz_npc_relationships SET bond=? WHERE npc_id=?",
                (bond, str(npc_id)),
            )
    row = c.execute(
        "SELECT day_index,npc_id,npc_name,location,scene,created_at "
        "FROM skaz_npc_encounters WHERE day_index=? AND npc_id=?",
        (int(day_index), str(npc_id)),
    ).fetchone()
    return dict(row) if row else None


def record_skaz_npc_encounter(day_index, npc_id, npc_name, location, scene, created_at,
                              relationship_effect=None):
    """Persist one encounter per day and update affinity exactly once."""
    with connect() as c:
        return _record_skaz_npc_encounter_with_connection(
            c, day_index, npc_id, npc_name, location, scene, created_at,
            relationship_effect=relationship_effect,
        )



def create_skaz_npc_event(npc_id, npc_name, day_index, event_type, title, body, created_at, location=''):
    """Store an NPC-initiated event once; repeated polling never duplicates it."""
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO skaz_npc_events(npc_id,npc_name,day_index,event_type,title,body,status,created_at,location) "
            "VALUES(?,?,?,?,?,?,'pending',?,?)",
            (str(npc_id),str(npc_name),int(day_index),str(event_type),str(title),str(body),str(created_at),str(location)),
        )
        row=c.execute(
            "SELECT id,npc_id,npc_name,day_index,event_type,title,body,status,created_at,location "
            "FROM skaz_npc_events WHERE npc_id=? AND day_index=?",
            (str(npc_id),int(day_index)),
        ).fetchone()
    return dict(row) if row else None


def get_skaz_npc_event(event_id):
    with connect() as c:
        row = c.execute(
            "SELECT id,npc_id,npc_name,day_index,event_type,title,body,status,created_at,location "
            "FROM skaz_npc_events WHERE id=?",
            (int(event_id),),
        ).fetchone()
    return dict(row) if row else None


def create_skaz_npc_meeting(event_id, created_at):
    """Accept an invitation once; the resident waits at the recorded location."""
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        event = c.execute(
            "SELECT id,npc_id,npc_name,day_index,event_type,status,location "
            "FROM skaz_npc_events WHERE id=?",
            (int(event_id),),
        ).fetchone()
        if not event or event["event_type"] != "meeting":
            return None
        existing = c.execute(
            "SELECT id,event_id,npc_id,npc_name,scheduled_day,location,status,last_checked_day,created_at,resolved_at "
            "FROM skaz_npc_meetings WHERE event_id=?",
            (int(event_id),),
        ).fetchone()
        if existing:
            return dict(existing)
        if event["status"] != "pending" or not event["location"]:
            return None
        cur = c.execute(
            "INSERT INTO skaz_npc_meetings(event_id,npc_id,npc_name,scheduled_day,location,status,last_checked_day,created_at) "
            "VALUES(?,?,?,?,?,'waiting',-1,?)",
            (int(event_id),event["npc_id"],event["npc_name"],int(event["day_index"])+1,event["location"],str(created_at)),
        )
        c.execute("UPDATE skaz_npc_events SET status='accepted' WHERE id=? AND status='pending'", (int(event_id),))
        row = c.execute(
            "SELECT id,event_id,npc_id,npc_name,scheduled_day,location,status,last_checked_day,created_at,resolved_at "
            "FROM skaz_npc_meetings WHERE id=?",
            (cur.lastrowid,),
        ).fetchone()
    return dict(row) if row else None


def decline_skaz_npc_meeting(event_id):
    with connect() as c:
        cursor = c.execute(
            "UPDATE skaz_npc_events SET status='dismissed' "
            "WHERE id=? AND event_type='meeting' AND status='pending'",
            (int(event_id),),
        )
        return cursor.rowcount > 0


def get_skaz_npc_meetings(status=None, limit=20):
    query = (
        "SELECT id,event_id,npc_id,npc_name,scheduled_day,location,status,last_checked_day,created_at,resolved_at "
        "FROM skaz_npc_meetings"
    )
    params = []
    if status:
        query += " WHERE status=?"
        params.append(str(status))
    query += " ORDER BY scheduled_day DESC,id DESC LIMIT ?"
    params.append(max(1,min(int(limit),50)))
    with connect() as c:
        rows = c.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def advance_skaz_npc_meetings(day_index, location, created_at):
    """Resolve accepted meetings idempotently; residents wait for up to three world days."""
    day = int(day_index)
    location = str(location)
    outcomes = []
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        rows = c.execute(
            "SELECT id,event_id,npc_id,npc_name,scheduled_day,location,status,last_checked_day "
            "FROM skaz_npc_meetings WHERE status='waiting' AND scheduled_day<=? "
            "AND last_checked_day<? ORDER BY scheduled_day,id",
            (day,day),
        ).fetchall()
        for meeting in rows:
            status = None
            delta = 0
            description = ""
            if location == meeting["location"]:
                status, delta = "met", 1
                description = f"Сказ пришёл на встречу с {meeting['npc_name']} в {location}"
            elif day >= int(meeting["scheduled_day"]) + 2:
                status, delta = "missed", -1
                description = f"Сказ не пришёл на встречу с {meeting['npc_name']} в {meeting['location']}"
            if status:
                cursor = c.execute(
                    "UPDATE skaz_npc_meetings SET status=?,last_checked_day=?,resolved_at=? "
                    "WHERE id=? AND status='waiting'",
                    (status,day,str(created_at),meeting["id"]),
                )
                if cursor.rowcount != 1:
                    continue
                c.execute(
                    "INSERT INTO skaz_npc_deeds(npc_id,npc_name,deed_type,description,trust_delta,created_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (meeting["npc_id"],meeting["npc_name"],"meeting_"+status,description,delta,str(created_at)),
                )
                c.execute(
                    "UPDATE skaz_npc_relationships SET trust=MAX(-10,MIN(10,trust+?)) WHERE npc_id=?",
                    (delta,meeting["npc_id"]),
                )
                outcomes.append({
                    "id":meeting["id"],"event_id":meeting["event_id"],"npc_id":meeting["npc_id"],
                    "npc_name":meeting["npc_name"],"location":meeting["location"],"status":status,
                    "description":description,
                })
                _append_skaz_life_ledger_entry(
                    c, day, "npc_meeting_" + status, description, created_at
                )
            else:
                c.execute(
                    "UPDATE skaz_npc_meetings SET last_checked_day=? WHERE id=? AND status='waiting'",
                    (day,meeting["id"]),
                )
    return outcomes


def get_skaz_npc_events(status="pending", limit=8):
    with connect() as c:
        rows=c.execute(
            "SELECT id,npc_id,npc_name,day_index,event_type,title,body,status,created_at "
            "FROM skaz_npc_events WHERE status=? ORDER BY day_index DESC,id DESC LIMIT ?",
            (str(status),max(1,min(int(limit),30))),
        ).fetchall()
    return [dict(row) for row in rows]



def expire_skaz_npc_events(current_day, max_age=7):
    """Dismiss unattended pending events after a week of world time.

    Accepted meetings and already resolved events are never touched. This
    prevents an old unread invitation/message from blocking that NPC forever.
    """
    cutoff = int(current_day) - max(1, int(max_age))
    with connect() as c:
        cursor = c.execute(
            "UPDATE skaz_npc_events SET status='dismissed' "
            "WHERE status='pending' AND day_index<=?",
            (cutoff,),
        )
        return cursor.rowcount


def has_skaz_npc_event(npc_id, event_type, title):
    """Check all event states so one-time follow-ups stay one-time after resolution."""
    with connect() as c:
        row = c.execute(
            "SELECT 1 FROM skaz_npc_events WHERE npc_id=? AND event_type=? AND title=? LIMIT 1",
            (str(npc_id), str(event_type), str(title)),
        ).fetchone()
    return row is not None

def get_skaz_npc_last_event_day(npc_id):
    """Return the latest event day, including resolved events, for cooldowns."""
    with connect() as c:
        row = c.execute(
            "SELECT MAX(day_index) AS last_day FROM skaz_npc_events WHERE npc_id=?",
            (str(npc_id),),
        ).fetchone()
    return row["last_day"] if row and row["last_day"] is not None else None


def resolve_skaz_npc_event(event_id, status="resolved", created_at=None):
    """Resolve a pending resident event once; completed requests affect the relationship."""
    if status not in ("resolved", "dismissed"):
        raise ValueError("Unsupported NPC event status")
    with connect() as c:
        event = c.execute(
            "SELECT npc_id,npc_name,event_type,title,body,status,created_at "
            "FROM skaz_npc_events WHERE id=?",
            (int(event_id),),
        ).fetchone()
        if not event or event["status"] != "pending":
            return False
        cursor = c.execute(
            "UPDATE skaz_npc_events SET status=? WHERE id=? AND status='pending'",
            (status, int(event_id)),
        )
        if cursor.rowcount != 1:
            return False
        # Only an explicitly completed request is a deed. Reading a note,
        # hearing a rumour, or declining an offer must not earn trust.
        if status == "resolved" and event["event_type"] == "request":
            c.execute(
                "UPDATE skaz_npc_relationships "
                "SET trust=MAX(-10,MIN(10,trust+1)) WHERE npc_id=?",
                (event["npc_id"],),
            )
            description = (
                f"Сказ выполнил просьбу «{event['title']}»: {event['body']}"
            )[:500]
            c.execute(
                "INSERT INTO skaz_npc_deeds"
                "(npc_id,npc_name,deed_type,description,trust_delta,created_at) "
                "VALUES(?,?, 'request_completed', ?,1,?)",
                (event["npc_id"], event["npc_name"], description,
                 str(created_at or event["created_at"])),
            )
        return True



def create_skaz_life_choice(day_index, prompt, options, created_at):
    """Persist one consequential two-way life choice for Skaz per world day."""
    import json
    if not isinstance(options, (list, tuple)) or len(options) != 2:
        raise ValueError("A life choice must have exactly two options")
    normalized = []
    for option in options:
        key = str(option.get("key", ""))
        focus = str(option.get("focus_project", ""))
        label = str(option.get("label", "")).strip()[:180]
        consequence = str(option.get("consequence", "")).strip()[:500]
        if key not in ("1", "2") or not label or not consequence or not focus:
            raise ValueError("Invalid life choice option")
        normalized.append({"key": key, "focus_project": focus, "label": label, "consequence": consequence})
    encoded = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
    with connect() as c:
        c.execute(
            "INSERT OR IGNORE INTO skaz_life_choices(day_index,prompt,options_json,created_at) VALUES(?,?,?,?)",
            (int(day_index), str(prompt)[:700], encoded, str(created_at)),
        )
        row = c.execute(
            "SELECT id,day_index,prompt,options_json,status,selected_key,consequence,focus_project,created_at,resolved_at "
            "FROM skaz_life_choices WHERE day_index=?", (int(day_index),)
        ).fetchone()
    return _decode_skaz_life_choice(row) if row else None


def _decode_skaz_life_choice(row):
    import json
    if not row:
        return None
    item = dict(row)
    try:
        item["options"] = json.loads(item.pop("options_json"))
    except (TypeError, ValueError):
        item["options"] = []
    return item


def get_skaz_life_choice(choice_id):
    with connect() as c:
        row = c.execute(
            "SELECT id,day_index,prompt,options_json,status,selected_key,consequence,focus_project,created_at,resolved_at "
            "FROM skaz_life_choices WHERE id=?", (int(choice_id),)
        ).fetchone()
    return _decode_skaz_life_choice(row)


def get_pending_skaz_life_choice():
    with connect() as c:
        row = c.execute(
            "SELECT id,day_index,prompt,options_json,status,selected_key,consequence,focus_project,created_at,resolved_at "
            "FROM skaz_life_choices WHERE status='pending' ORDER BY day_index DESC,id DESC LIMIT 1"
        ).fetchone()
    return _decode_skaz_life_choice(row)


def get_latest_skaz_life_choice():
    with connect() as c:
        row = c.execute(
            "SELECT id,day_index,prompt,options_json,status,selected_key,consequence,focus_project,created_at,resolved_at "
            "FROM skaz_life_choices ORDER BY day_index DESC,id DESC LIMIT 1"
        ).fetchone()
    return _decode_skaz_life_choice(row)


def get_skaz_life_focus():
    with connect() as c:
        row = c.execute(
            "SELECT focus_project FROM skaz_life_choices "
            "WHERE status='chosen' AND focus_project IS NOT NULL "
            "ORDER BY day_index DESC,id DESC LIMIT 1"
        ).fetchone()
    return row["focus_project"] if row else None


def resolve_skaz_life_choice(choice_id, option_key, resolved_at):
    key = str(option_key)
    if key not in ("1", "2"):
        return None
    with connect() as c:
        # Serialize the state transition. Two concurrent callbacks must not both
        # observe a pending choice and attempt to apply different consequences.
        c.execute("BEGIN IMMEDIATE")
        row = c.execute(
            "SELECT id,day_index,prompt,options_json,status,selected_key,consequence,focus_project,created_at,resolved_at "
            "FROM skaz_life_choices WHERE id=? AND status='pending'", (int(choice_id),)
        ).fetchone()
        choice = _decode_skaz_life_choice(row)
        if not choice:
            return None
        selected = next((option for option in choice["options"] if option["key"] == key), None)
        if not selected:
            return None
        cur = c.execute(
            "UPDATE skaz_life_choices SET status='chosen',selected_key=?,consequence=?,focus_project=?,resolved_at=? "
            "WHERE id=? AND status='pending'",
            (key, selected["consequence"], selected["focus_project"], str(resolved_at), int(choice_id)),
        )
        if cur.rowcount != 1:
            return None
        choice.update({
            "status": "chosen", "selected_key": key,
            "consequence": selected["consequence"],
            "focus_project": selected["focus_project"],
            "resolved_at": str(resolved_at),
            "selected_option": selected,
        })
        _append_skaz_life_ledger_entry(
            c, choice["day_index"], "life_choice",
            f"Сказ вместе с собеседником выбрал: {selected['label']}. "
            f"Последствие: {selected['consequence']}",
            resolved_at,
        )
        return choice



def get_skaz_npc_relationships():
    with connect() as c:
        rows=c.execute("SELECT npc_id,npc_name,encounters,first_day,last_day,last_location,bond,trust FROM skaz_npc_relationships ORDER BY last_day DESC,npc_name").fetchall()
    return [dict(row) for row in rows]


def get_skaz_npc_history(npc_id, limit=10):
    npc_id = str(npc_id)
    limit = max(1, min(int(limit), 50))
    with connect() as c:
        _ensure_skaz_creative_story_tables(c)
        ordinary = c.execute(
            "SELECT day_index,npc_id,npc_name,location,scene,created_at "
            "FROM skaz_npc_encounters WHERE npc_id=?",
            (npc_id,),
        ).fetchall()
        creative = c.execute(
            "SELECT day_index,npc_id,npc_name,location,summary AS scene,created_at,"
            "story_id,scene_id FROM skaz_creative_story_npc_effects WHERE npc_id=?",
            (npc_id,),
        ).fetchall()
    combined = [dict(row) for row in ordinary] + [
        {**dict(row), "source": "creative_story"} for row in creative
    ]
    combined.sort(key=lambda row: (int(row["day_index"]), str(row.get("created_at") or "")))
    return combined[-limit:]

def create_skaz_npc_promise(event_id, promise_text, created_at):
    """Accept a request explicitly and record the promise once."""
    with connect() as c:
        # Serialize the read-check-insert sequence. Without an immediate write
        # lock, two simultaneous Telegram updates could both observe no promise
        # and create duplicate open obligations for the same request.
        c.execute("BEGIN IMMEDIATE")
        event = c.execute("SELECT id,npc_id,npc_name,status FROM skaz_npc_events WHERE id=?", (int(event_id),)).fetchone()
        if not event or event["status"] not in ("pending", "accepted"):
            return None
        row = c.execute("SELECT id,npc_id,npc_name,event_id,promise_text,status,created_at,resolved_at FROM skaz_npc_promises WHERE event_id=? AND status='open'", (int(event_id),)).fetchone()
        if row:
            return dict(row)
        cur = c.execute("INSERT INTO skaz_npc_promises(npc_id,npc_name,event_id,promise_text,status,created_at) VALUES(?,?,?,?, 'open', ?)", (event["npc_id"],event["npc_name"],int(event_id),str(promise_text)[:500],str(created_at)))
        c.execute("UPDATE skaz_npc_events SET status='accepted' WHERE id=? AND status IN ('pending','accepted')", (int(event_id),))
        row = c.execute("SELECT id,npc_id,npc_name,event_id,promise_text,status,created_at,resolved_at FROM skaz_npc_promises WHERE id=?", (cur.lastrowid,)).fetchone()
    return dict(row) if row else None

def get_skaz_npc_promises(status="open", limit=20):
    with connect() as c:
        rows = c.execute("SELECT id,npc_id,npc_name,event_id,promise_text,status,created_at,resolved_at FROM skaz_npc_promises WHERE status=? ORDER BY id DESC LIMIT ?", (str(status),max(1,min(int(limit),50)))).fetchall()
    return [dict(row) for row in rows]

def resolve_skaz_npc_promise(promise_id, outcome, created_at):
    """Close a promise once; keeping or breaking it changes durable trust."""
    if outcome not in ("kept", "broken"):
        raise ValueError("Unsupported promise outcome")
    delta = 2 if outcome == "kept" else -2
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT npc_id,npc_name,event_id,promise_text,status FROM skaz_npc_promises WHERE id=?", (int(promise_id),)).fetchone()
        if not row or row["status"] != "open":
            return False
        c.execute("UPDATE skaz_npc_promises SET status=?,resolved_at=? WHERE id=? AND status='open'", (outcome,str(created_at),int(promise_id)))
        if c.execute("SELECT changes()").fetchone()[0] != 1:
            return False
        c.execute("UPDATE skaz_npc_relationships SET trust=MAX(-10,MIN(10,trust+?)) WHERE npc_id=?", (delta,row["npc_id"]))
        if row["event_id"] is not None:
            c.execute("UPDATE skaz_npc_events SET status=? WHERE id=? AND status='accepted'", ("resolved" if outcome == "kept" else "dismissed", row["event_id"]))
        action = "сдержал обещание" if outcome == "kept" else "не выполнил обещание"
        description = f"Сказ {action} для {row['npc_name']}: «{row['promise_text']}»."
        c.execute("INSERT INTO skaz_npc_deeds(npc_id,npc_name,deed_type,description,trust_delta,created_at) VALUES(?,?,?,?,?,?)", (row["npc_id"],row["npc_name"],outcome,description,delta,str(created_at)))
        _append_skaz_life_ledger_entry(
            c, _latest_skaz_life_day(c), "npc_promise_" + outcome,
            description, created_at,
        )
    return True

def record_skaz_npc_favor(npc_id, deed_type, description, created_at):
    """Record an explicitly completed favor and apply a small trust change."""
    if deed_type not in ("helped", "help_received"):
        raise ValueError("Unsupported favor type")
    with connect() as c:
        row = c.execute("SELECT npc_name FROM skaz_npc_relationships WHERE npc_id=?", (str(npc_id),)).fetchone()
        if not row:
            return None
        delta = 1
        c.execute("INSERT INTO skaz_npc_deeds(npc_id,npc_name,deed_type,description,trust_delta,created_at) VALUES(?,?,?,?,?,?)", (str(npc_id),row["npc_name"],deed_type,str(description)[:500],delta,str(created_at)))
        c.execute("UPDATE skaz_npc_relationships SET trust=MAX(-10,MIN(10,trust+?)) WHERE npc_id=?", (delta,str(npc_id)))
        _append_skaz_life_ledger_entry(
            c, _latest_skaz_life_day(c), "npc_favor_" + deed_type,
            f"Поступок в отношениях с {row['npc_name']}: {str(description)[:500]}.",
            created_at,
        )
        result = c.execute("SELECT npc_id,npc_name,trust FROM skaz_npc_relationships WHERE npc_id=?", (str(npc_id),)).fetchone()
    return dict(result) if result else None

def get_skaz_npc_deeds(npc_id, limit=10):
    with connect() as c:
        rows = c.execute("SELECT id,npc_id,npc_name,deed_type,description,trust_delta,created_at FROM skaz_npc_deeds WHERE npc_id=? ORDER BY id DESC LIMIT ?", (str(npc_id),max(1,min(int(limit),30)))).fetchall()
    return [dict(row) for row in reversed(rows)]

def create_skaz_npc_debt(npc_id, debtor, description, created_at):
    if debtor not in ('skaz', 'npc'):
        raise ValueError('Unsupported debt owner')
    description = str(description).strip()[:500]
    if not description:
        raise ValueError('Debt description is required')
    with connect() as c:
        relation = c.execute('SELECT npc_name FROM skaz_npc_relationships WHERE npc_id=?', (str(npc_id),)).fetchone()
        if not relation:
            return None
        cur = c.execute("INSERT INTO skaz_npc_debts(npc_id,npc_name,debtor,description,status,created_at) VALUES(?,?,?,?,'open',?)", (str(npc_id),relation['npc_name'],debtor,description,str(created_at)))
        owner = "Сказ должен" if debtor == "skaz" else f"{relation['npc_name']} должен Сказу"
        _append_skaz_life_ledger_entry(
            c, _latest_skaz_life_day(c), "npc_debt_opened",
            f"Записан долг: {owner} — «{description}» ({relation['npc_name']}).",
            created_at,
        )
        row = c.execute('SELECT id,npc_id,npc_name,debtor,description,status,created_at,settled_at FROM skaz_npc_debts WHERE id=?', (cur.lastrowid,)).fetchone()
    return dict(row) if row else None

def get_skaz_npc_debts(status='open', npc_id=None, limit=30):
    query = 'SELECT id,npc_id,npc_name,debtor,description,status,created_at,settled_at FROM skaz_npc_debts WHERE status=?'
    args = [str(status)]
    if npc_id is not None:
        query += ' AND npc_id=?'
        args.append(str(npc_id))
    query += ' ORDER BY id DESC LIMIT ?'
    args.append(max(1, min(int(limit), 50)))
    with connect() as c:
        rows = c.execute(query, args).fetchall()
    return [dict(row) for row in rows]

def settle_skaz_npc_debt(debt_id, created_at):
    with connect() as c:
        row = c.execute('SELECT npc_id,npc_name,debtor,description,status FROM skaz_npc_debts WHERE id=?', (int(debt_id),)).fetchone()
        if not row or row['status'] != 'open':
            return False
        c.execute("UPDATE skaz_npc_debts SET status='settled',settled_at=? WHERE id=? AND status='open'", (str(created_at),int(debt_id)))
        if c.execute('SELECT changes()').fetchone()[0] != 1:
            return False
        c.execute('UPDATE skaz_npc_relationships SET trust=MAX(-10,MIN(10,trust+1)) WHERE npc_id=?', (row['npc_id'],))
        payer = "Сказ вернул" if row["debtor"] == "skaz" else f"{row['npc_name']} вернул Сказу"
        description = f"{payer}: «{row['description']}»."
        c.execute("INSERT INTO skaz_npc_deeds(npc_id,npc_name,deed_type,description,trust_delta,created_at) VALUES(?,?, 'debt_settled', ?,1,?)", (row['npc_id'],row['npc_name'],description,str(created_at)))
        _append_skaz_life_ledger_entry(
            c, _latest_skaz_life_day(c), "npc_debt_settled", description, created_at
        )
    return True

def get_preferred_name(user_id):
    """Return a user's explicitly chosen form of address, shared across chats."""
    with connect() as c:
        row = c.execute(
            "SELECT preferred_name FROM user_preferences WHERE user_id=?",
            (int(user_id),),
        ).fetchone()
    return row["preferred_name"] if row else None


def set_preferred_name(user_id, preferred_name, updated_at):
    """Persist a name the user explicitly chose; never infer it from profile metadata."""
    value = " ".join(str(preferred_name or "").split()).strip()[:48]
    if not value:
        raise ValueError("Preferred name cannot be empty")
    with connect() as c:
        c.execute(
            "INSERT INTO user_preferences(user_id,preferred_name,updated_at) VALUES(?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "preferred_name=excluded.preferred_name,updated_at=excluded.updated_at",
            (int(user_id), value, str(updated_at)),
        )
    return value


def clear_preferred_name(user_id):
    """Forget a user's chosen form of address."""
    with connect() as c:
        cursor = c.execute(
            "DELETE FROM user_preferences WHERE user_id=?",
            (int(user_id),),
        )
        return cursor.rowcount > 0


def register_private_contact(chat_id, created_at):
    """Remember a private chat only after its user has contacted the bot."""
    with connect() as c:
        c.execute(
            "INSERT INTO private_contacts(chat_id,enabled,last_user_at,last_sent_at) VALUES(?,1,?,NULL) "
            "ON CONFLICT(chat_id) DO UPDATE SET last_user_at=excluded.last_user_at",
            (chat_id, created_at),
        )


def set_private_contact_enabled(chat_id, enabled, created_at=None):
    """Allow or suppress proactive private messages without disabling replies."""
    with connect() as c:
        c.execute(
            "INSERT INTO private_contacts(chat_id,enabled,last_user_at,last_sent_at) "
            "VALUES(?,?,?,NULL) "
            "ON CONFLICT(chat_id) DO UPDATE SET enabled=excluded.enabled, "
            "last_user_at=CASE WHEN excluded.last_user_at='' THEN private_contacts.last_user_at "
            "ELSE excluded.last_user_at END",
            (chat_id, int(bool(enabled)), created_at or ""),
        )


def get_private_contacts():
    with connect() as c:
        return [dict(row) for row in c.execute(
            "SELECT chat_id,enabled,last_user_at,last_sent_at FROM private_contacts WHERE enabled=1"
        ).fetchall()]


def mark_private_proactive_sent(chat_id, created_at):
    with connect() as c:
        c.execute("UPDATE private_contacts SET last_sent_at=? WHERE chat_id=? AND enabled=1",
                  (created_at, chat_id))


def get_enabled_group_chats():
    """Return enabled group chats with recent participant activity and last Skaz note."""
    with connect() as c:
        rows = c.execute(
            "SELECT s.chat_id,MAX(m.created_at) AS last_user_at,"
            "COALESCE(g.last_sent_at,'') AS last_sent_at,"
            "COALESCE(g.last_message,'') AS last_message "
            "FROM settings s JOIN messages m ON m.chat_id=s.chat_id "
            "LEFT JOIN group_proactive g ON g.chat_id=s.chat_id "
            "WHERE s.enabled=1 AND s.chat_id<0 GROUP BY s.chat_id,g.last_sent_at,g.last_message"
        ).fetchall()
    return [dict(row) for row in rows]


def mark_group_proactive_sent(chat, sent_at, message):
    with connect() as c:
        c.execute(
            "INSERT INTO group_proactive(chat_id,last_sent_at,last_message) VALUES(?,?,?) "
            "ON CONFLICT(chat_id) DO UPDATE SET last_sent_at=excluded.last_sent_at,"
            "last_message=excluded.last_message",
            (int(chat), str(sent_at), str(message)[:4000]),
        )


def get_group_person_profiles(chat, limit=30):
    """Return safe cross-chat profiles only for people who have messages in this group."""
    with connect() as c:
        rows = c.execute(
            "SELECT m.user_id,m.display_name,p.group_profile,MAX(m.id) AS latest_id "
            "FROM messages m JOIN memory_consents mc "
            "ON mc.chat_id=m.chat_id AND mc.user_id=m.user_id "
            "JOIN person_profiles p ON p.user_id=m.user_id "
            "WHERE m.chat_id=? AND mc.enabled=1 AND m.created_at>=mc.updated_at "
            "AND p.group_profile<>'' GROUP BY m.user_id,m.display_name,p.group_profile "
            "ORDER BY latest_id DESC LIMIT ?",
            (int(chat), max(1, min(int(limit), 50))),
        ).fetchall()
    return [dict(row) for row in rows]
_ARTIFACT_CONSULTATION_SELECT = (
    "id,chat_id,user_id,artifact_id,prompt_message_id,advice,decision_reply,"
    "outcome_reply,status,created_at,updated_at,decision_day,followup_day,"
    "decision_type,action_key,world_outcome,action_applied_day"
)


def create_skaz_artifact_consultation_prompt(chat_id, user_id, artifact_id, prompt_message_id, created_at):
    """Open one reply-linked consultation per person and chat; never mix people or chats."""
    artifact = str(artifact_id or "").strip()[:80]
    if not artifact or int(prompt_message_id) <= 0:
        return None
    with connect() as c:
        active = c.execute(
            "SELECT id FROM skaz_artifact_consultations WHERE chat_id=? AND user_id=? "
            "AND status IN ('awaiting_advice','advice_received') ORDER BY id DESC LIMIT 1",
            (int(chat_id), int(user_id)),
        ).fetchone()
        if active:
            return None
        c.execute(
            "INSERT OR IGNORE INTO skaz_artifact_consultations "
            "(chat_id,user_id,artifact_id,prompt_message_id,status,created_at,updated_at) "
            "VALUES(?,?,?,?, 'awaiting_advice',?,?)",
            (int(chat_id), int(user_id), artifact, int(prompt_message_id), str(created_at), str(created_at)),
        )
        row = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations "
            "WHERE chat_id=? AND user_id=? AND prompt_message_id=?",
            (int(chat_id), int(user_id), int(prompt_message_id)),
        ).fetchone()
    return dict(row) if row else None


def get_pending_skaz_artifact_consultation(chat_id, user_id, prompt_message_id):
    with connect() as c:
        row = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations "
            "WHERE chat_id=? AND user_id=? AND prompt_message_id=? AND status='awaiting_advice'",
            (int(chat_id), int(user_id), int(prompt_message_id)),
        ).fetchone()
    return dict(row) if row else None


def record_skaz_artifact_advice(consultation_id, advice, updated_at):
    value = " ".join(str(advice or "").split()).strip()[:2500]
    if not value:
        return None
    with connect() as c:
        c.execute(
            "UPDATE skaz_artifact_consultations SET advice=?,status='advice_received',updated_at=? "
            "WHERE id=? AND status='awaiting_advice'",
            (value, str(updated_at), int(consultation_id)),
        )
        row = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations WHERE id=?",
            (int(consultation_id),),
        ).fetchone()
    return dict(row) if row else None


def get_latest_open_skaz_artifact_consultation(chat_id, user_id):
    with connect() as c:
        row = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations "
            "WHERE chat_id=? AND user_id=? AND status IN ('awaiting_advice','advice_received') "
            "ORDER BY id DESC LIMIT 1",
            (int(chat_id), int(user_id)),
        ).fetchone()
    return dict(row) if row else None


def get_skaz_artifact_consultations(chat_id, user_id, limit=5):
    with connect() as c:
        rows = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations "
            "WHERE chat_id=? AND user_id=? ORDER BY id DESC LIMIT ?",
            (int(chat_id), int(user_id), max(1, min(int(limit), 20))),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def resolve_skaz_artifact_consultation(consultation_id, decision_reply, day_index, updated_at, decision_type="undetermined", action_key="observe"):
    """Persist Skaz's own decision and schedule a later consequence check."""
    value = str(decision_reply or "").strip()[:4000]
    if not value:
        return None
    day = int(day_index)
    with connect() as c:
        cur = c.execute(
            "UPDATE skaz_artifact_consultations SET decision_reply=?,status='considered',"
            "decision_day=?,followup_day=?,decision_type=?,action_key=?,updated_at=? "
            "WHERE id=? AND status='advice_received'",
            (value, day, day + 3, str(decision_type or "undetermined")[:24],
             str(action_key or "observe")[:48], str(updated_at), int(consultation_id)),
        )
        row = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations WHERE id=?",
            (int(consultation_id),),
        ).fetchone()
    return dict(row) if row and (cur.rowcount == 1 or row["status"] == "considered") else None


def get_due_skaz_artifact_consultations(chat_id, user_id, day_index):
    with connect() as c:
        rows = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations "
            "WHERE chat_id=? AND user_id=? AND status='considered' AND followup_day<=? "
            "AND action_applied_day IS NOT NULL ORDER BY followup_day,id",
            (int(chat_id), int(user_id), int(day_index)),
        ).fetchall()
    return [dict(row) for row in rows]


def complete_skaz_artifact_consultation_outcome(consultation_id, outcome_reply, day_index, updated_at):
    value = str(outcome_reply or "").strip()[:4000]
    if not value:
        return None
    with connect() as c:
        cur = c.execute(
            "UPDATE skaz_artifact_consultations SET outcome_reply=?,status='outcome_reported',updated_at=? "
            "WHERE id=? AND status='considered' AND followup_day<=? AND action_applied_day IS NOT NULL",
            (value, str(updated_at), int(consultation_id), int(day_index)),
        )
        row = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations WHERE id=?",
            (int(consultation_id),),
        ).fetchone()
    return dict(row) if row and (cur.rowcount == 1 or row["status"] == "outcome_reported") else None

def get_due_skaz_artifact_actions(day_index):
    """Return world actions whose three-day delay has elapsed and is not yet applied."""
    with connect() as c:
        rows = c.execute(
            "SELECT id,artifact_id,decision_type,action_key,followup_day "
            "FROM skaz_artifact_consultations WHERE status='considered' "
            "AND followup_day<=? AND action_applied_day IS NULL ORDER BY followup_day,id",
            (int(day_index),),
        ).fetchall()
    return [dict(row) for row in rows]


def mark_skaz_artifact_action_applied(consultation_id, world_outcome, day_index, updated_at):
    """Attach one deterministic world-state consequence to a consultation, once."""
    value = str(world_outcome or "").strip()[:1000]
    if not value:
        return None
    with connect() as c:
        c.execute(
            "UPDATE skaz_artifact_consultations SET world_outcome=?,action_applied_day=?,updated_at=? "
            "WHERE id=? AND status='considered' AND action_applied_day IS NULL",
            (value, int(day_index), str(updated_at), int(consultation_id)),
        )
        row = c.execute(
            f"SELECT {_ARTIFACT_CONSULTATION_SELECT} FROM skaz_artifact_consultations WHERE id=?",
            (int(consultation_id),),
        ).fetchone()
    return dict(row) if row else None

"""Privacy-preserving runtime diagnostics and optional private GitHub sync."""
import asyncio
import base64
import gzip
import hashlib
import json
import logging
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

import aiohttp

log = logging.getLogger("chronicle.diagnostics")
DATA_DIR = Path(os.getenv("SKAZ_DATA_DIR", str(Path(__file__).parent)))
DIAGNOSTICS_FILE = DATA_DIR / "diagnostics.jsonl"
MAX_BYTES = 512 * 1024
REPOSITORY = "RazbitandUnichtoshen/Perepiskaskaz"
# The payload is gzip-compressed; keep the extension truthful so downloaded
# reports can be decoded without guessing their actual format.
REMOTE_PATH = "diagnostics/android/latest.jsonl.gz"
_write_lock = threading.Lock()


def _safe(value, limit=240):
    text = str(value or "")
    text = re.sub(
        r"(?i)-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        "[REDACTED PRIVATE KEY]", text,
    )
    text = re.sub(r"(?i)bearer\s+\S+", "Bearer [REDACTED]", text)
    text = re.sub(r"(?i)bot[0-9]{5,}:[A-Za-z0-9_-]+", "[REDACTED TELEGRAM TOKEN]", text)
    text = re.sub(r"(?i)(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})", "[REDACTED GITHUB TOKEN]", text)
    text = re.sub(r"(?i)xox[baprs]-[A-Za-z0-9-]{10,}", "[REDACTED SLACK TOKEN]", text)
    text = re.sub(r"(?i)AKIA[0-9A-Z]{16}", "[REDACTED AWS KEY]", text)
    text = re.sub(r"(?i)(sk-or-v1-|sk-[a-z0-9_-]{12,})[a-z0-9_-]+", "[REDACTED API KEY]", text)
    text = re.sub(
        r"(?i)([?&](?:access_token|api[_-]?key|token|secret|password)=)[^&\s]+",
        lambda match: match.group(1) + "[REDACTED]", text,
    )
    text = re.sub(
        r"(?i)(token|api[_ -]?key|authorization|password|secret)(\s*[:=]\s*)[^\s,;&]+",
        lambda match: match.group(1) + match.group(2) + "[REDACTED]",
        text,
    )
    return text.replace("\n", " ")[:limit]

def record_diagnostic(event, **fields):
    """Persist only operational metadata; never pass prompts, messages, or credentials."""
    allowed = {
        "model", "http_status", "provider_code", "provider_message",
        "attempt", "elapsed_ms", "exception_type", "stage", "telegram_error",
        "retry_after", "fallback_count", "quota_reset_at",
        "database_exists", "database_size_bytes", "database_readable",
        "database_wal_present", "database_shm_present",
        "sqlite_quick_check", "sqlite_integrity_check",
        # Compact classifier telemetry; never include message text or prompts.
        "intent", "act", "strategy", "confidence", "provider",
        # Owner-panel and Android/Python IPC health; never include message text.
        "component", "operation", "status", "count", "queue_depth",
        "state_age_seconds", "file_exists", "owner_match", "target_is_owner",
        "action_type", "request_type", "error_type", "recipients_count",
        "actions_count", "events_count", "state_size_bytes", "uptime_seconds",
        "age_ms", "poll_ms", "schema_version", "result_code", "heartbeat_age_seconds",
        "cooldown_remaining_seconds", "failure_count"
    }
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": _safe(event, 80),
    }
    for key, value in fields.items():
        if key in allowed and value is not None:
            entry[key] = _safe(value, 300) if isinstance(value, str) else value
    line = json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n"
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with _write_lock:
            if DIAGNOSTICS_FILE.exists() and DIAGNOSTICS_FILE.stat().st_size + len(line.encode("utf-8")) > MAX_BYTES:
                oldest = DATA_DIR / "diagnostics.jsonl.2"
                previous = DATA_DIR / "diagnostics.jsonl.1"
                if oldest.exists():
                    oldest.unlink()
                if previous.exists():
                    previous.replace(oldest)
                DIAGNOSTICS_FILE.replace(previous)
            with DIAGNOSTICS_FILE.open("a", encoding="utf-8") as handle:
                handle.write(line)
                handle.flush()
                os.fsync(handle.fileno())
    except OSError:
        log.exception("Could not persist diagnostic event")


async def upload_diagnostics(token, repository=REPOSITORY):
    """Replace one private GitHub file with the latest redacted diagnostic snapshot."""
    if not token:
        return False
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        candidates = [
            DATA_DIR / "diagnostics.jsonl.2",
            DATA_DIR / "diagnostics.jsonl.1",
            DIAGNOSTICS_FILE,
            DATA_DIR / "owner_panel" / "android-diagnostics.jsonl.1",
            DATA_DIR / "owner_panel" / "android-diagnostics.jsonl",
        ]
        entries = []
        for path in candidates:
            if path.is_file():
                try:
                    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                        try:
                            item = json.loads(raw_line)
                            if isinstance(item, dict) and item.get("timestamp") and item.get("event"):
                                entries.append(item)
                        except (TypeError, ValueError):
                            continue
                except OSError:
                    continue
        entries.sort(key=lambda item: str(item.get("timestamp") or ""))
        lines = [json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in entries[-1500:]]
        snapshot = "\n".join(lines) + ("\n" if lines else "")
        if not snapshot:
            return False
        compressed = gzip.compress(snapshot.encode("utf-8"), mtime=0)
        encoded = base64.b64encode(compressed).decode("ascii")
        if len(encoded) > 900_000:
            # Keep the uploaded representation gzip-compressed even when trimming.
            trimmed = snapshot[-450_000:]
            encoded = base64.b64encode(gzip.compress(trimmed.encode("utf-8"), mtime=0)).decode("ascii")

        headers = {
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Skaz-Android-Diagnostics",
        }
        url = "https://api.github.com/repos/" + repository + "/contents/" + REMOTE_PATH
        timeout = aiohttp.ClientTimeout(total=25, connect=10, sock_read=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            sha = None
            async with session.get(url, headers=headers, params={"ref": "main"}) as response:
                if response.status == 200:
                    remote = await response.json(content_type=None)
                    sha = remote.get("sha")
                elif response.status != 404:
                    log.warning("GitHub diagnostics lookup failed: HTTP %s", response.status)
                    record_diagnostic("github_upload_failed",http_status=response.status,stage="lookup")
                    return False
            payload = {
                "message": "chore(diagnostics): update sanitized Android runtime report",
                "content": encoded,
                "branch": "main",
            }
            if sha:
                payload["sha"] = sha
            async with session.put(url, headers=headers, json=payload) as response:
                if response.status not in (200, 201):
                    body = await response.text()
                    log.warning("GitHub diagnostics upload failed: HTTP %s %s", response.status, _safe(body, 180))
                    record_diagnostic("github_upload_failed",http_status=response.status,stage="upload")
                    return False
        log.info("Sanitized diagnostics uploaded to private GitHub repository")
        return True
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError) as error:
        log.warning("GitHub diagnostics upload unavailable: %s", type(error).__name__)
        record_diagnostic("github_upload_failed",exception_type=type(error).__name__,stage="network")
        return False


def _redact_conversation_text(value):
    """Remove credential-shaped strings while preserving ordinary conversation text."""
    text = str(value or "")
    patterns = (
        (r"(?i)-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", "[ЗАКРЫТЫЙ КЛЮЧ СКРЫТ]"),
        (r"(?i)bearer\s+\S+", "Bearer [СКРЫТО]"),
        (r"(?i)bot[0-9]{5,}:[A-Za-z0-9_-]+", "[ТОКЕН TELEGRAM СКРЫТ]"),
        (r"(?i)(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})", "[ТОКЕН GITHUB СКРЫТ]"),
        (r"(?i)xox[baprs]-[A-Za-z0-9-]{10,}", "[ТОКЕН SLACK СКРЫТ]"),
        (r"(?i)AKIA[0-9A-Z]{16}", "[КЛЮЧ AWS СКРЫТ]"),
        (r"(?i)sk-or-v1-[a-z0-9_-]{12,}", "[КЛЮЧ API СКРЫТ]"),
        (r"(?i)sk-[a-z0-9_-]{20,}", "[КЛЮЧ API СКРЫТ]"),
        (r"(?i)(api[_ -]?key|token|password|пароль|ключ)\s*[:=]\s*[^\s,;\[]+",
         r"\1=[СКРЫТО]"),
    )
    for pattern, replacement in patterns:
        text = re.sub(pattern, replacement, text)
    return text


def build_conversation_snapshot(records, max_records=100000):
    """Build a bounded JSONL transcript from all retained conversation records."""
    selected = list(records)[-max(1, min(int(max_records), 100000)):]
    lines = []
    for record in selected:
        role = "Сказ" if record.get("role") == "assistant" else _safe(record.get("speaker", "Собеседник"), 80)
        item = {
            "time": _safe(record.get("time", ""), 48),
            "role": role or "Собеседник",
            "text": _redact_conversation_text(record.get("text", ""))[:4000],
        }
        if record.get("source_id") is not None:
            item["source_id"] = _safe(record.get("source_id"), 48)
        lines.append(json.dumps(item, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines) + ("\n" if lines else "")


def conversation_archive_path(chat_id):
    """Return a versioned per-chat path with no raw Telegram ID in the filename."""
    number = int(chat_id)
    kind = "private" if number > 0 else "group"
    digest = hashlib.sha256(str(abs(number)).encode("ascii")).hexdigest()
    return f"conversations/v2/{kind}_{digest}.jsonl.gz"


_conversation_upload_locks = {}

async def upload_chat_conversation(token, chat_id, records, repository=REPOSITORY):
    """Refresh the authorized chat transcript in the private repository."""
    if not token or not str(chat_id).lstrip("-").isdigit():
        return False
    chat_number = int(chat_id)
    snapshot = build_conversation_snapshot(records)
    if not snapshot:
        return False
    compressed = gzip.compress(snapshot.encode("utf-8"), mtime=0)
    encoded = base64.b64encode(compressed).decode("ascii")
    if len(encoded) > 900_000:
        record_diagnostic("conversation_upload_skipped", stage="archive_too_large")
        return False
    remote_path = conversation_archive_path(chat_id)  # v2 never overwrites legacy archive paths.
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Skaz-Automatic-Conversation-Archive",
    }
    url = "https://api.github.com/repos/" + repository + "/contents/" + remote_path
    timeout = aiohttp.ClientTimeout(total=30, connect=10, sock_read=15)
    lock = _conversation_upload_locks.setdefault(chat_number, asyncio.Lock())
    try:
        async with lock:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                sha = None
                async with session.get(url, headers=headers, params={"ref": "main"}) as response:
                    if response.status == 200:
                        remote = await response.json(content_type=None)
                        sha = remote.get("sha")
                    elif response.status != 404:
                        record_diagnostic("conversation_upload_failed", http_status=response.status, stage="lookup")
                        return False
                payload = {
                    "message": "chore(conversations): refresh automatic chat archive",
                    "content": encoded,
                    "branch": "main",
                }
                if sha:
                    payload["sha"] = sha
                async with session.put(url, headers=headers, json=payload) as response:
                    if response.status not in (200, 201):
                        record_diagnostic("conversation_upload_failed", http_status=response.status, stage="upload")
                        return False
        record_diagnostic("conversation_upload_succeeded", stage="upload")
        return True
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError) as error:
        record_diagnostic("conversation_upload_failed", exception_type=type(error).__name__, stage="network")
        return False


# Backward-compatible import name for any older deployment.
upload_private_conversation = upload_chat_conversation


def inspect_sqlite_database(db_path=None):
    """Read-only SQLite health snapshot; never creates, repairs, or mutates a database."""
    path = Path(db_path) if db_path is not None else DATA_DIR / "group_chronicle.db"
    result = {
        "exists": path.is_file(),
        "size_bytes": path.stat().st_size if path.is_file() else 0,
        "wal_present": Path(str(path) + "-wal").is_file(),
        "shm_present": Path(str(path) + "-shm").is_file(),
        "readable": False,
        "quick_check": None,
        "integrity_check": None,
        "error_type": None,
    }
    if not result["exists"]:
        return result

    connection = None
    try:
        # mode=ro prevents SQLite from creating a missing file or applying writes.
        connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
        connection.execute("PRAGMA query_only=ON")
        result["quick_check"] = [row[0] for row in connection.execute("PRAGMA quick_check")]
        result["integrity_check"] = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        result["readable"] = True
    except (sqlite3.Error, OSError, ValueError) as error:
        result["error_type"] = type(error).__name__
    finally:
        if connection is not None:
            connection.close()
    return result


def record_sqlite_health(db_path=None):
    """Inspect the active SQLite file read-only and persist only non-content health metadata."""
    snapshot = inspect_sqlite_database(db_path)
    quick = snapshot.get("quick_check")
    integrity = snapshot.get("integrity_check")
    record_diagnostic(
        "sqlite_startup_health",
        stage="after_init_db",
        database_exists=bool(snapshot.get("exists")),
        database_size_bytes=int(snapshot.get("size_bytes") or 0),
        database_readable=bool(snapshot.get("readable")),
        database_wal_present=bool(snapshot.get("wal_present")),
        database_shm_present=bool(snapshot.get("shm_present")),
        sqlite_quick_check=";".join(str(item) for item in quick)[:120] if quick is not None else "not_run",
        sqlite_integrity_check=";".join(str(item) for item in integrity)[:120] if integrity is not None else "not_run",
    )
    return snapshot

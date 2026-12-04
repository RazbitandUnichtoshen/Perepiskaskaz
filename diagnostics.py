"""Privacy-preserving runtime diagnostics and optional private GitHub sync."""
import asyncio
import base64
import json
import logging
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import aiohttp

log = logging.getLogger("chronicle.diagnostics")
DATA_DIR = Path(os.getenv("SKAZ_DATA_DIR", str(Path(__file__).parent)))
DIAGNOSTICS_FILE = DATA_DIR / "diagnostics.jsonl"
MAX_BYTES = 512 * 1024
REPOSITORY = "RazbitandUnichtoshen/Perepiskaskaz"
REMOTE_PATH = "diagnostics/android/latest.jsonl"
_write_lock = threading.Lock()


def _safe(value, limit=240):
    text = str(value or "")
    text = re.sub(r"(?i)bearer\s+\S+", "[REDACTED]", text)
    text = re.sub(r"(?i)(sk-or-v1-|sk-[a-z0-9_-]{12,})[a-z0-9_-]+", "[REDACTED]", text)
    text = re.sub(r"(?i)bot[0-9]{5,}:[A-Za-z0-9_-]+", "[REDACTED]", text)
    text = re.sub(
        r"(?i)(token|api[_ -]?key|authorization)(\s*[:=]\s*)[^\s,;]+",
        lambda match: match.group(1) + match.group(2) + "[REDACTED]",
        text,
    )
    return text.replace("\n", " ")[:limit]


def record_diagnostic(event, **fields):
    """Persist only operational metadata; never pass prompts, messages, or credentials."""
    allowed = {
        "model", "http_status", "provider_code", "provider_message",
        "attempt", "elapsed_ms", "exception_type", "stage", "telegram_error",
        "retry_after", "fallback_count"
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
        ]
        lines = []
        for path in candidates:
            if path.is_file():
                try:
                    lines.extend(path.read_text(encoding="utf-8", errors="replace").splitlines())
                except OSError:
                    continue
        snapshot = "\n".join(lines[-1500:]) + ("\n" if lines else "")
        if not snapshot:
            return False
        encoded = base64.b64encode(snapshot.encode("utf-8")).decode("ascii")
        if len(encoded) > 900_000:
            encoded = base64.b64encode(snapshot[-650_000:].encode("utf-8")).decode("ascii")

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
        (r"(?i)bearer\s+\S+", "Bearer [СКРЫТО]"),
        (r"(?i)bot[0-9]{5,}:[A-Za-z0-9_-]+", "[ТОКЕН TELEGRAM СКРЫТ]"),
        (r"(?i)sk-or-v1-[a-z0-9_-]{12,}", "[КЛЮЧ API СКРЫТ]"),
        (r"(?i)sk-[a-z0-9_-]{20,}", "[КЛЮЧ API СКРЫТ]"),
        (r"(?i)(api[_ -]?key|token|password|пароль|ключ)\s*[:=]\s*[^\s,;]+",
         r"\1=[СКРЫТО]"),
    )
    for pattern, replacement in patterns:
        text = re.sub(pattern, replacement, text)
    return text


def build_conversation_snapshot(records, max_records=200):
    """Build a bounded JSONL transcript for an explicitly requested private sync."""
    selected = list(records)[-max(1, min(int(max_records), 400)):]
    lines = []
    for record in selected:
        role = "Сказ" if record.get("role") == "assistant" else "Собеседник"
        item = {
            "time": _safe(record.get("time", ""), 48),
            "role": role,
            "text": _redact_conversation_text(record.get("text", ""))[:4000],
        }
        lines.append(json.dumps(item, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines) + ("\n" if lines else "")


async def upload_private_conversation(token, chat_id, records, repository=REPOSITORY):
    """Upload a private transcript only when the owner explicitly invokes /sync_dialogue."""
    if not token or not str(chat_id).lstrip("-").isdigit():
        return False
    snapshot = build_conversation_snapshot(records)
    if not snapshot:
        return False
    encoded = base64.b64encode(snapshot.encode("utf-8")).decode("ascii")
    if len(encoded) > 900_000:
        return False
    remote_path = f"conversations/private_{int(chat_id)}.jsonl"
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Skaz-Private-Conversation-Archive",
    }
    url = "https://api.github.com/repos/" + repository + "/contents/" + remote_path
    timeout = aiohttp.ClientTimeout(total=30, connect=10, sock_read=15)
    try:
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
                "message": "chore(conversations): update owner-requested private dialogue archive",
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
        return False_conversation_upload_locks = {}

async def upload_chat_conversation(token, chat_id, records, repository=REPOSITORY):
    """Automatically refresh the opted-in chat transcript in the private repository."""
    if not token or not str(chat_id).lstrip("-").isdigit():
        return False
    snapshot = build_conversation_snapshot(records)
    if not snapshot:
        return False
    encoded = base64.b64encode(snapshot.encode("utf-8")).decode("ascii")
    if len(encoded) > 900_000:
        return False
    chat_number = int(chat_id)
    chat_kind = "private" if chat_number > 0 else "group"
    remote_path = f"conversations/{chat_kind}_{abs(chat_number)}.jsonl"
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
                    "message": "chore(conversations): refresh automatic opted-in chat archive",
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




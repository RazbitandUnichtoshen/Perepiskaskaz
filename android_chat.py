"""Private in-app chat IPC for the Android Skaz manager.

Messages stay in the app-private data directory. They are never forwarded to
Telegram. The existing bot process supplies the same Skaz persona and AI router.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("chronicle.android_chat")
MAX_MESSAGE_CHARS = 4000
MAX_HISTORY_MESSAGES = 80
REQUEST_ID_RE = re.compile(r"^[a-f0-9-]{16,64}$")


def _paths(data_dir):
    root = Path(data_dir) / "android_chat"
    inbox = root / "inbox"
    responses = root / "responses"
    inbox.mkdir(parents=True, exist_ok=True)
    responses.mkdir(parents=True, exist_ok=True)
    return root, inbox, responses, root / "history.json"


def _write_json_atomic(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def load_history(data_dir):
    root, _, _, history_path = _paths(data_dir)
    try:
        payload = json.loads(history_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    if not isinstance(payload, list):
        return []
    result = []
    for item in payload[-MAX_HISTORY_MESSAGES:]:
        if not isinstance(item, dict) or item.get("role") not in {"user", "assistant"}:
            continue
        text = str(item.get("text") or "").strip()
        if text:
            result.append({
                "role": item["role"],
                "text": text[:MAX_MESSAGE_CHARS],
                "created_at": str(item.get("created_at") or ""),
            })
    return result


def _save_history(data_dir, history):
    _, _, _, history_path = _paths(data_dir)
    _write_json_atomic(history_path, history[-MAX_HISTORY_MESSAGES:])


async def process_chat_request(request, data_dir, owner_id, reply_callback):
    """Validate and answer one local chat request; callback receives text + history."""
    if not isinstance(request, dict):
        return {"status": "rejected", "message": "Некорректный запрос."}
    request_id = str(request.get("id") or "")
    if not REQUEST_ID_RE.fullmatch(request_id):
        return {"status": "rejected", "message": "Некорректный идентификатор сообщения."}
    # The inbox lives in app-private storage; an omitted owner field means
    # this trusted local caller is the configured owner. If supplied, it must match.
    request_owner = str(request.get("owner_id") or owner_id or "")
    if not owner_id or request_owner != str(owner_id):
        return {"status": "rejected", "message": "Проверка владельца не пройдена."}
    user_text = str(request.get("text") or "").strip()
    if not user_text or len(user_text) > MAX_MESSAGE_CHARS:
        return {"status": "rejected", "message": "Сообщение пустое или слишком длинное."}

    _, _, responses, _ = _paths(data_dir)
    response_path = responses / (request_id + ".json")
    if response_path.exists():
        try:
            return json.loads(response_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    history = load_history(data_dir)
    now = datetime.now(timezone.utc).isoformat()
    history.append({"role": "user", "text": user_text, "created_at": now})
    _save_history(data_dir, history)
    try:
        answer = str(await reply_callback(user_text, history[-MAX_HISTORY_MESSAGES:])).strip()
        if not answer:
            raise RuntimeError("empty_reply")
        history.append({
            "role": "assistant",
            "text": answer[:MAX_MESSAGE_CHARS],
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
        _save_history(data_dir, history)
        result = {
            "status": "ok",
            "id": request_id,
            "reply": answer[:MAX_MESSAGE_CHARS],
            "history_count": len(history),
        }
    except Exception as error:
        log.warning("Android chat turn failed (%s)", type(error).__name__)
        result = {
            "status": "error",
            "id": request_id,
            "message": "Не получилось ответить. Проверь подключение Сказа и попробуй ещё раз.",
        }
    _write_json_atomic(response_path, result)
    return result


async def android_chat_loop(
    data_dir, owner_id, reply_callback, diagnostic=None,
    history_loader=None, history_migrator=None,
):
    """Poll app-private inbox; SQLite is canonical, JSON is the Android UI mirror."""
    _, inbox, responses, _ = _paths(data_dir)
    try:
        legacy_history = load_history(data_dir)
        if history_migrator:
            history_migrator(legacy_history)
        if history_loader:
            current_history = history_loader()
            if isinstance(current_history, list):
                _save_history(data_dir, current_history)
    except Exception as error:
        # A transcript migration problem must not prevent the local chat from starting.
        log.warning("Android chat history synchronization failed (%s)", type(error).__name__)
    started = time.monotonic()
    log.info("Android private chat IPC started")
    while True:
        try:
            pending = sorted(inbox.glob("*.json"))[:4]
            for request_path in pending:
                try:
                    request = json.loads(request_path.read_text(encoding="utf-8"))
                except Exception as error:
                    log.warning("Android chat request rejected (%s)", type(error).__name__)
                    request_path.unlink(missing_ok=True)
                    continue
                request_path.unlink(missing_ok=True)
                request_id = str(request.get("id") or "") if isinstance(request, dict) else ""
                if not REQUEST_ID_RE.fullmatch(request_id):
                    continue
                response_path = responses / (request_id + ".json")
                if response_path.exists():
                    continue
                began = time.monotonic()
                result = await process_chat_request(request, data_dir, owner_id, reply_callback)
                if not response_path.exists():
                    _write_json_atomic(response_path, result)
                if diagnostic:
                    try:
                        diagnostic(
                            "android_chat_turn",
                            component="android_chat",
                            operation="reply",
                            status=str(result.get("status") or "unknown"),
                            elapsed_ms=int((time.monotonic() - began) * 1000),
                            history_count=int(result.get("history_count") or 0),
                        )
                    except Exception:
                        log.debug("Android chat diagnostic callback failed")
        except asyncio.CancelledError:
            raise
        except Exception as error:
            log.exception("Android chat IPC loop failed (%s)", type(error).__name__)
        await asyncio.sleep(0.7)

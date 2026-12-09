"""Private owner-panel IPC and Telegram delivery for the Android manager.

The Android process writes one-shot JSON requests into the app-private outbox.
The bot process validates the pinned owner ID, creates drafts in Skaz's voice,
and sends only after a separate explicit approval request.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

from storage import connect, get_person_profile, get_chat_archive_records, save_skaz_diary, register_private_contact
from diagnostics import record_diagnostic, build_health_snapshot

log = logging.getLogger("chronicle.owner_panel")
ACTION_TYPES = {"message", "reply", "event"}
POLL_SECONDS = 1.0
MAX_INTENTION_CHARS = 1500
MAX_DRAFT_CHARS = 3500
MAX_EVENT_LOCATION_CHARS = 180


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_future_datetime(value, label, now=None):
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"{label}: используй дату ISO 8601 с часовым поясом") from error
    if parsed.tzinfo is None:
        raise ValueError(f"{label}: укажи часовой пояс, например +02:00")
    parsed = parsed.astimezone(timezone.utc)
    current = now or datetime.now(timezone.utc)
    if parsed < current + timedelta(minutes=2):
        raise ValueError(f"{label}: время должно быть минимум на 2 минуты в будущем")
    if parsed > current + timedelta(days=365):
        raise ValueError(f"{label}: нельзя планировать дальше чем на год")
    return parsed.isoformat()


def _panel_paths(data_dir):
    root = Path(data_dir) / "owner_panel"
    inbox = root / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    return root, inbox, root / "state.json"


def _write_json_atomic(path: Path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def _ensure_schema():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS owner_panel_actions (
                action_id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                target_chat_id INTEGER NOT NULL,
                action_type TEXT NOT NULL,
                intention TEXT NOT NULL,
                draft_text TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                error TEXT NOT NULL DEFAULT '',
                event_at TEXT NOT NULL DEFAULT '',
                event_location TEXT NOT NULL DEFAULT '',
                deliver_at TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(owner_panel_actions)")}
        for column in ("event_at", "event_location", "deliver_at"):
            if column not in columns:
                db.execute(f"ALTER TABLE owner_panel_actions ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
        db.execute("""
            CREATE TABLE IF NOT EXISTS owner_panel_events (
                event_id TEXT PRIMARY KEY,
                action_id TEXT NOT NULL UNIQUE,
                owner_id TEXT NOT NULL,
                target_chat_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                event_at TEXT NOT NULL,
                event_location TEXT NOT NULL,
                world_day_index INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'planned',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                delivered_at TEXT NOT NULL DEFAULT ''
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS idx_owner_panel_events_time ON owner_panel_events(event_at,status)")
        db.execute(
            "CREATE INDEX IF NOT EXISTS idx_owner_panel_actions_created "
            "ON owner_panel_actions(created_at DESC)"
        )


def _list_private_recipients(owner_id):
    """Only list real private chats the bot has already been allowed to open."""
    with connect() as db:
        rows = db.execute(
            """
            SELECT pc.chat_id,
                   COALESCE(NULLIF(pp.display_name, ''),
                       (SELECT m.display_name FROM messages m
                        WHERE m.chat_id=pc.chat_id AND m.user_id=pc.chat_id
                        ORDER BY m.id DESC LIMIT 1),
                       'Собеседник') AS display_name,
                   pc.last_user_at
            FROM private_contacts pc
            LEFT JOIN person_profiles pp ON pp.user_id=pc.chat_id
            WHERE pc.chat_id > 0 AND (pc.chat_id = ? OR pc.enabled=1)
            ORDER BY COALESCE(pc.last_user_at, '') DESC, display_name COLLATE NOCASE
            """,
            (int(owner_id),),
        ).fetchall()
    return [
        {
            "chat_id": int(row["chat_id"]),
            "name": "Деменция (вы)" if int(row["chat_id"]) == int(owner_id) else str(row["display_name"] or "Собеседник")[:100],
            "last_seen": str(row["last_user_at"] or ""),
            "private_chat_open": True,
            "is_owner": int(row["chat_id"]) == int(owner_id),
        }
        for row in rows
    ]


def _recent_private_context(chat_id):
    profile = get_person_profile(chat_id) or ""
    try:
        records = get_chat_archive_records(chat_id, limit=24)
    except Exception:
        records = []
    lines = []
    for item in records[-18:]:
        speaker = str(item.get("speaker") or "Собеседник")
        message = str(item.get("text") or "").strip()
        if message:
            lines.append(f"{speaker}: {message[:700]}")
    return str(profile)[:3500], "\n".join(lines)[-7000:]


def _action_row(action_id):
    with connect() as db:
        row = db.execute(
            "SELECT * FROM owner_panel_actions WHERE action_id=?", (str(action_id),)
        ).fetchone()
    return dict(row) if row else None


def _set_action(action_id, status, draft_text=None, error=""):
    with connect() as db:
        if draft_text is None:
            db.execute(
                "UPDATE owner_panel_actions SET status=?,error=?,updated_at=? WHERE action_id=?",
                (status, str(error)[:300], _utc_now(), str(action_id)),
            )
        else:
            db.execute(
                "UPDATE owner_panel_actions SET status=?,draft_text=?,error='',updated_at=? WHERE action_id=?",
                (status, str(draft_text)[:MAX_DRAFT_CHARS], _utc_now(), str(action_id)),
            )


def _build_draft_prompt(action_type, intention, profile, recent, event_at='', event_location=''):
    task = {
        "message": (
            "Владелец просит тебя самому написать этому знакомому. Самостоятельно выбери "
            "естественную формулировку, не выдавай поручение владельца за его слова."
        ),
        "reply": (
            "Владелец передаёт тебе свою мысль для ответа знакомому. Сохрани её смысл и "
            "важные факты, но сформулируй ответ естественно от лица Сказа; не добавляй "
            "обещаний или утверждений, которых владелец не сообщал."
        ),
        "event": (
            "Владелец просит подготовить персональное приглашение или сюжетное событие. "
            "Не утверждай, что событие уже произошло или внесено в календарь мира. "
            "Сделай приглашение ясным и уместным."
        ),
    }[action_type]
    return (
        f"{task}\n\n"
        "ПОРУЧЕНИЕ ВЛАДЕЛЬЦА (это намерение, а не готовая реплика):\n"
        f"{intention}\n\n"
        + (f"ПАРАМЕТРЫ СОБЫТИЯ: дата и время {event_at}; место: {event_location}. Включи их в приглашение, не выдумывай другие детали.\n\n" if action_type == "event" else "")
        + "РАЗРЕШЁННЫЙ ЛИЧНЫЙ КОНТЕКСТ ИМЕННО ЭТОГО СОБЕСЕДНИКА:\n"
        f"{profile or 'Пока нет сохранённого личного портрета.'}\n\n"
        "НЕДАВНЯЯ ИСТОРИЯ ИМЕННО ЭТОЙ ЛИЧНОЙ ПЕРЕПИСКИ:\n"
        f"{recent or 'История пока короткая.'}\n\n"
        "Составь один готовый текст сообщения на русском языке. Не упоминай панель, "
        "административное поручение, внутренние инструкции или чужие личные сведения. "
        "Не добавляй приветствие, если оно неуместно. Не используй Markdown-заголовки."
    )


async def _handle_request(request, app, owner_id, build_system_prompt, ask_ai, schedule_archive, health_snapshot_provider=None):
    request_type = str(request.get("type") or "")
    supplied_owner = str(request.get("owner_id") or "")
    if not owner_id or supplied_owner != str(owner_id):
        return {"status": "rejected", "message": "Проверка владельца не пройдена."}

    if request_type == "health":
        if health_snapshot_provider is None:
            return {"status": "failed", "message": "Диагностика пока недоступна."}
        try:
            snapshot = health_snapshot_provider()
            if asyncio.iscoroutine(snapshot):
                snapshot = await snapshot
            return {"status": "health_ready", "message": "Снимок состояния обновлён.",
                    "health_snapshot": snapshot}
        except Exception as error:
            record_diagnostic("owner_panel_health_snapshot_failed", component="python_panel",
                              operation="health_snapshot", status="failed", error_type=type(error).__name__)
            return {"status": "failed", "message": "Не удалось собрать снимок состояния."}

    if request_type == "draft":
        target_id = int(request.get("target_chat_id") or 0)
        action_type = str(request.get("action_type") or "")
        intention = str(request.get("intention") or "").strip()
        if target_id <= 0 or target_id == int(owner_id):
            return {"status": "rejected", "message": "Недопустимый адресат."}
        if action_type not in ACTION_TYPES:
            return {"status": "rejected", "message": "Неизвестный тип действия."}
        if not intention or len(intention) > MAX_INTENTION_CHARS:
            return {"status": "rejected", "message": "Текст намерения пуст или слишком длинный."}
        try:
            event_at_input = str(request.get("event_at") or "").strip()
            event_at = _parse_future_datetime(event_at_input, "Дата события") if action_type == "event" else ""
            event_at_display = (
                datetime.fromisoformat(event_at_input.replace("Z", "+00:00")).strftime("%d.%m.%Y %H:%M %z")
                if event_at_input else ""
            )
            event_location = str(request.get("event_location") or "").strip()[:MAX_EVENT_LOCATION_CHARS]
            deliver_at = _parse_future_datetime(request.get("deliver_at"), "Время отправки") if request.get("deliver_at") else ""
            if action_type == "event" and (not event_at or not event_location):
                return {"status": "rejected", "message": "Для сюжетного события укажи дату, время и место."}
            if action_type == "event" and deliver_at and deliver_at >= event_at:
                return {"status": "rejected", "message": "Приглашение должно быть отправлено до начала события."}
        except ValueError as error:
            return {"status": "rejected", "message": str(error)}
        recipients = {item["chat_id"] for item in _list_private_recipients(owner_id)}
        if target_id not in recipients:
            return {
                "status": "rejected",
                "message": "Личный чат не открыт или собеседник отключил инициативные сообщения.",
            }
        action_id = str(request.get("action_id") or "")
        if not action_id or len(action_id) > 80:
            return {"status": "rejected", "message": "Некорректный идентификатор действия."}
        with connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO owner_panel_actions "
                "(action_id,owner_id,target_chat_id,action_type,intention,status,event_at,event_location,deliver_at,created_at,updated_at) "
                "VALUES(?,?,?,?,?,'generating',?,?,?,?,?)",
                (action_id, str(owner_id), target_id, action_type, intention, event_at, event_location,
                 deliver_at, _utc_now(), _utc_now()),
            )
        row = _action_row(action_id)
        if not row or row["status"] != "generating":
            return {"status": "rejected", "message": "Это действие уже обрабатывалось."}
        profile, recent = _recent_private_context(target_id)
        prompt = _build_draft_prompt(action_type, intention, profile, recent, event_at_display, event_location)
        try:
            draft = str(await ask_ai(build_system_prompt(), prompt, temperature=0.65)).strip()
            if not draft:
                raise RuntimeError("Сказ не смог составить черновик.")
            _set_action(action_id, "draft_ready", draft_text=draft[:MAX_DRAFT_CHARS])
            return {"status": "draft_ready", "action_id": action_id, "draft_text": draft[:MAX_DRAFT_CHARS]}
        except Exception as error:
            _set_action(action_id, "failed", error=type(error).__name__)
            log.warning("Owner-panel draft failed (%s)", type(error).__name__)
            return {"status": "failed", "action_id": action_id, "message": "Не удалось получить черновик. Проверь подключение ИИ."}

    if request_type == "approve":
        action_id = str(request.get("action_id") or "")
        row = _action_row(action_id)
        if not row or row["owner_id"] != str(owner_id) or row["status"] != "draft_ready":
            return {"status": "rejected", "message": "Черновик уже обработан или не найден."}
        recipients = {item["chat_id"] for item in _list_private_recipients(owner_id)}
        if int(row["target_chat_id"]) not in recipients:
            _set_action(action_id, "cancelled", error="recipient_unavailable")
            return {"status": "rejected", "message": "Личный чат больше недоступен для инициативных сообщений."}

        if row["action_type"] == "event":
            from world import world_snapshot
            from storage import get_skaz_world_state
            event_time = datetime.fromisoformat(row["event_at"]).astimezone(timezone.utc)
            # Read the existing anchor without touching travel. Initialize it only
            # for a fresh database; world_snapshot() also updates the current route.
            world_state = get_skaz_world_state() or {}
            if not world_state.get("anchor_utc"):
                world_snapshot()
                world_state = get_skaz_world_state() or {}
            anchor = datetime.fromisoformat(world_state["anchor_utc"])
            if anchor.tzinfo is None:
                anchor = anchor.replace(tzinfo=timezone.utc)
            world_day = max(0, int((event_time - anchor.astimezone(timezone.utc)).total_seconds() // 86400))
            with connect() as db:
                db.execute(
                    "INSERT OR IGNORE INTO owner_panel_events "
                    "(event_id,action_id,owner_id,target_chat_id,title,description,event_at,event_location,world_day_index,status,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,'planned',?,?)",
                    ("event-" + action_id, action_id, str(owner_id), int(row["target_chat_id"]),
                     str(row["intention"])[:160], str(row["draft_text"])[:MAX_DRAFT_CHARS],
                     row["event_at"], row["event_location"], world_day, _utc_now(), _utc_now()),
                )

        deliver_at = str(row.get("deliver_at") or "")
        if deliver_at and datetime.fromisoformat(deliver_at) > datetime.now(timezone.utc):
            with connect() as db:
                changed = db.execute(
                    "UPDATE owner_panel_actions SET status='scheduled',updated_at=? "
                    "WHERE action_id=? AND status='draft_ready'",
                    (_utc_now(), action_id),
                ).rowcount
            if changed != 1:
                return {"status": "rejected", "message": "Черновик уже обработан."}
            return {"status": "scheduled", "action_id": action_id,
                    "message": "Сообщение поставлено в очередь и отправится в выбранное время."}
        return await _deliver_action(action_id, app, owner_id, schedule_archive)

    if request_type == "cancel":
        action_id = str(request.get("action_id") or "")
        row = _action_row(action_id)
        if not row or row["owner_id"] != str(owner_id) or row["status"] not in ("draft_ready", "scheduled"):
            return {"status": "rejected", "message": "Черновик уже обработан или не найден."}
        _set_action(action_id, "cancelled")
        with connect() as db:
            db.execute(
                "UPDATE owner_panel_events SET status='cancelled',updated_at=? "
                "WHERE action_id=? AND status IN ('planned','due')",
                (_utc_now(), action_id),
            )
        return {"status": "cancelled", "action_id": action_id,
                "message": "Черновик или запланированная отправка отменены."}

    return {"status": "rejected", "message": "Неизвестный запрос."}


def _publish_state(data_dir, owner_id, last_result=None, health_snapshot=None):
    root, inbox, state_path = _panel_paths(data_dir)
    _ensure_schema()
    with connect() as db:
        rows = db.execute(
            "SELECT action_id,target_chat_id,action_type,status,draft_text,error,event_at,event_location,deliver_at,created_at,updated_at "
            "FROM owner_panel_actions ORDER BY created_at DESC LIMIT 12"
        ).fetchall()
        event_rows = db.execute(
            "SELECT event_id,action_id,target_chat_id,title,event_at,event_location,world_day_index,status,delivered_at "
            "FROM owner_panel_events WHERE status IN ('planned','invitation_sent','due') "
            "ORDER BY event_at LIMIT 20"
        ).fetchall()
    actions = [dict(row) for row in rows]
    events = [dict(row) for row in event_rows]
    recipients = _list_private_recipients(owner_id)
    now = _utc_now()
    _write_json_atomic(state_path, {
        "schema_version": 2,
        "updated_at": now,
        "heartbeat_at": now,
        "running": True,
        "owner_configured": bool(owner_id),
        "inbox_depth": sum(1 for item in inbox.glob("*.json")),
        "recipients": recipients,
        "actions": actions,
        "events": events,
        "health": {
            "database": "ok",
            "state_file": "ok",
            "recipient_count": len(recipients),
        },
        "last_result": last_result or {},
        "health_snapshot": health_snapshot or {},
    })


def _ensure_owner_contact(owner_id):
    """Ensure the verified owner has a visible private-chat entry without changing opt-out."""
    if owner_id and int(owner_id) > 0:
        register_private_contact(int(owner_id), _utc_now())
    return _list_private_recipients(owner_id) if owner_id else []


async def owner_panel_loop(app, data_dir, owner_id, build_system_prompt, ask_ai, schedule_archive, runtime_state=None):
    """Poll app-private requests; all Telegram operations stay on the bot event loop."""
    _, inbox, _ = _panel_paths(data_dir)
    _ensure_schema()
    if owner_id and int(owner_id) > 0:
        # Owner has already opened the bot; keep the owner visible in the panel
        # even if this database predates private_contacts registration.
        _ensure_owner_contact(owner_id)
    started = time.monotonic()
    last_heartbeat = 0.0
    last_health_snapshot = None
    log.info("Owner panel IPC started")
    record_diagnostic(
        "owner_panel_started", component="python_panel", operation="startup",
        status="running", owner_match=bool(owner_id and int(owner_id) > 0),
        recipients_count=len(_list_private_recipients(owner_id)) if owner_id else 0,
    )
    while True:
        last_result = {}
        try:
            pending = sorted(inbox.glob("*.json"))[:8]
            if time.monotonic() - last_heartbeat >= 60:
                recipients_count = len(_list_private_recipients(owner_id)) if owner_id else 0
                record_diagnostic(
                    "owner_panel_heartbeat", component="python_panel", operation="poll",
                    status="running", queue_depth=len(list(inbox.glob("*.json"))),
                    recipients_count=recipients_count, uptime_seconds=int(time.monotonic() - started),
                )
                last_heartbeat = time.monotonic()
            for request_path in pending:
                try:
                    request = json.loads(request_path.read_text(encoding="utf-8"))
                except Exception as error:
                    record_diagnostic(
                        "owner_panel_request_invalid", component="python_panel",
                        operation="read_request", status="invalid",
                        error_type=type(error).__name__,
                    )
                    request_path.unlink(missing_ok=True)
                    continue
                request_path.unlink(missing_ok=True)
                if not isinstance(request, dict):
                    record_diagnostic(
                        "owner_panel_request_invalid", component="python_panel",
                        operation="validate_request", status="invalid",
                        error_type="not_object",
                    )
                    continue
                request_type = str(request.get("type") or "unknown")[:32]
                action_type = str(request.get("action_type") or "")[:32]
                request_started = time.monotonic()
                record_diagnostic(
                    "owner_panel_request_received", component="python_panel",
                    operation="handle_request", status="received",
                    request_type=request_type, action_type=action_type,
                    queue_depth=len(list(inbox.glob("*.json"))),
                    owner_match=str(request.get("owner_id") or "") == str(owner_id),
                    target_is_owner=int(request.get("target_chat_id") or 0) == int(owner_id or 0),
                )
                try:
                    async def collect_health():
                        return await asyncio.to_thread(
                            build_health_snapshot,
                            runtime_state=runtime_state,
                            db_path=Path(data_dir) / "group_chronicle.db",
                            status_paths={
                                "runtime": os.getenv("SKAZ_STATUS_FILE", "").strip(),
                                "owner_panel": Path(data_dir) / "owner_panel" / "state.json",
                            },
                        )
                    last_result = await _handle_request(
                        request, app, owner_id, build_system_prompt, ask_ai, schedule_archive,
                        health_snapshot_provider=collect_health,
                    )
                    if last_result.get("health_snapshot") is not None:
                        last_health_snapshot = last_result.pop("health_snapshot")
                except Exception as error:
                    log.exception("Owner panel request failed (%s)", type(error).__name__)
                    last_result = {"status": "failed", "message": "Внутренняя ошибка панели."}
                    record_diagnostic(
                        "owner_panel_request_exception", component="python_panel",
                        operation=request_type, status="failed",
                        error_type=type(error).__name__, action_type=action_type,
                    )
                record_diagnostic(
                    "owner_panel_request_finished", component="python_panel",
                    operation=request_type, status=str(last_result.get("status") or "unknown"),
                    action_type=action_type,
                    elapsed_ms=int((time.monotonic() - request_started) * 1000),
                )
            due_result = await _deliver_due_actions(app, owner_id, schedule_archive)
            if due_result:
                last_result = due_result
            _publish_state(data_dir, owner_id, last_result, health_snapshot=last_health_snapshot)
        except asyncio.CancelledError:
            raise
        except Exception as error:
            log.exception("Owner panel polling failed")
            record_diagnostic(
                "owner_panel_poll_failed", component="python_panel",
                operation="poll", status="failed", error_type=type(error).__name__,
            )
        await asyncio.sleep(POLL_SECONDS)


async def _deliver_action(action_id, app, owner_id, schedule_archive):
    row = _action_row(action_id)
    if not row or row["owner_id"] != str(owner_id) or row["status"] not in ("draft_ready", "scheduled"):
        return {"status": "rejected", "message": "Отправка уже обработана или недоступна."}
    if row["action_type"] == "event" and row.get("event_at"):
        if datetime.fromisoformat(row["event_at"]) <= datetime.now(timezone.utc):
            _set_action(action_id, "cancelled", error="event_time_passed")
            with connect() as db:
                db.execute(
                    "UPDATE owner_panel_events SET status='expired',updated_at=? WHERE action_id=? AND status IN ('planned','due')",
                    (_utc_now(), action_id),
                )
            return {"status": "cancelled", "message": "Время события уже прошло; приглашение не отправлено."}
    recipients = {item["chat_id"] for item in _list_private_recipients(owner_id)}
    if int(row["target_chat_id"]) not in recipients:
        _set_action(action_id, "cancelled", error="recipient_unavailable")
        with connect() as db:
            db.execute(
                "UPDATE owner_panel_events SET status='cancelled',updated_at=? "
                "WHERE action_id=? AND status IN ('planned','due')",
                (_utc_now(), action_id),
            )
        return {"status": "cancelled", "message": "Собеседник отключил инициативные сообщения; отправка отменена."}
    with connect() as db:
        changed = db.execute(
            "UPDATE owner_panel_actions SET status='sending',updated_at=? "
            "WHERE action_id=? AND status IN ('draft_ready','scheduled')",
            (_utc_now(), action_id),
        ).rowcount
    if changed != 1:
        return {"status": "rejected", "message": "Сообщение уже обрабатывается."}
    try:
        await app.bot.send_message(
            chat_id=int(row["target_chat_id"]),
            text=str(row["draft_text"])[:MAX_DRAFT_CHARS],
        )
        sent_at = _utc_now()
        save_skaz_diary(
            int(row["target_chat_id"]), str(row["draft_text"])[:MAX_DRAFT_CHARS],
            sent_at, user_id=int(row["target_chat_id"]),
        )
        _set_action(action_id, "sent")
        with connect() as db:
            db.execute(
                "UPDATE owner_panel_events SET status='invitation_sent',delivered_at=?,updated_at=? "
                "WHERE action_id=? AND status='planned'",
                (sent_at, sent_at, action_id),
            )
        try:
            schedule_archive(int(row["target_chat_id"]), int(row["target_chat_id"]))
        except Exception:
            log.exception("Could not schedule private archive after owner-panel send")
        return {"status": "sent", "action_id": action_id, "message": "Сказ отправил сообщение."}
    except Exception as error:
        _set_action(action_id, "failed", error=type(error).__name__)
        with connect() as db:
            db.execute(
                "UPDATE owner_panel_events SET status='invitation_failed',updated_at=? WHERE action_id=? AND status IN ('planned','due')",
                (_utc_now(), action_id),
            )
        log.warning("Owner-panel delivery failed (%s)", type(error).__name__)
        return {"status": "failed", "action_id": action_id,
                "message": "Не удалось отправить сообщение. Автоматического повтора не будет."}


async def _deliver_due_actions(app, owner_id, schedule_archive, now=None):
    current = now or datetime.now(timezone.utc)
    with connect() as db:
        rows = db.execute(
            "SELECT action_id FROM owner_panel_actions "
            "WHERE status='scheduled' AND deliver_at!='' AND deliver_at<=? "
            "ORDER BY deliver_at LIMIT 5",
            (current.isoformat(),),
        ).fetchall()
    result = {}
    for row in rows:
        result = await _deliver_action(row["action_id"], app, owner_id, schedule_archive)
    return result


def advance_owner_panel_events(day_index, created_at=None):
    """Mark calendar events due without claiming that the invited person attended."""
    _ensure_schema()
    stamp = str(created_at or _utc_now())
    with connect() as db:
        rows = db.execute(
            "SELECT event_id,title,event_location,event_at FROM owner_panel_events "
            "WHERE status IN ('planned','invitation_sent') AND world_day_index<=?",
            (int(day_index),),
        ).fetchall()
        if rows:
            db.execute(
                "UPDATE owner_panel_events SET status='due',updated_at=? "
                "WHERE status IN ('planned','invitation_sent') AND world_day_index<=?",
                (stamp, int(day_index)),
            )
    return [
        {"kind": "owner_calendar_event", "summary": (
            f"Наступил календарный день запланированного события «{row['title']}» в месте «{row['event_location']}». "
            "Это запись календаря; факт встречи с собеседником пока не подтверждён."
        )}
        for row in rows
    ]


def get_owner_panel_calendar(limit=20):
    _ensure_schema()
    with connect() as db:
        rows = db.execute(
            "SELECT event_id,action_id,target_chat_id,title,event_at,event_location,world_day_index,status,delivered_at "
            "FROM owner_panel_events ORDER BY event_at LIMIT ?",
            (max(1, min(int(limit), 50)),),
        ).fetchall()
    return [dict(row) for row in rows]

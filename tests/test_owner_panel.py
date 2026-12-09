import asyncio

import owner_panel
import storage


def setup_database(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "owner_panel.db")
    storage.init_db()
    owner_panel._ensure_schema()


def test_private_recipient_list_includes_owner_but_excludes_groups_and_quiet_contacts(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    storage.register_private_contact(101, "2026-12-08T10:00:00Z")
    storage.register_private_contact(202, "2026-12-08T11:00:00Z")
    storage.register_private_contact(900, "2026-12-08T09:00:00Z")
    storage.set_private_contact_enabled(202, False)
    storage.save_person_profile(101, "Лис", "Личный портрет", "2026-12-08T12:00:00Z")

    recipients = owner_panel._list_private_recipients(900)

    assert recipients == [
        {
            "chat_id": 101,
            "name": "Лис",
            "last_seen": "2026-12-08T10:00:00Z",
            "private_chat_open": True,
            "is_owner": False,
        },
        {
            "chat_id": 900,
            "name": "Деменция (вы)",
            "last_seen": "2026-12-08T09:00:00Z",
            "private_chat_open": True,
            "is_owner": True,
        },
    ]


def test_owner_contact_is_created_for_panel_without_resetting_opt_out(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    storage.set_private_contact_enabled(900, False, "2026-12-08T10:00:00Z")

    recipients = owner_panel._ensure_owner_contact(900)

    owner = next(item for item in recipients if item["chat_id"] == 900)
    assert owner["is_owner"] is True
    assert owner["name"] == "Деменция (вы)"
    with storage.connect() as db:
        row = db.execute("SELECT enabled FROM private_contacts WHERE chat_id=900").fetchone()
    assert row["enabled"] == 0


def test_publish_state_contains_fresh_health_and_owner(tmp_path, monkeypatch):
    import json

    setup_database(tmp_path, monkeypatch)
    owner_panel._ensure_owner_contact(900)
    owner_panel._publish_state(tmp_path, 900, {"status": "idle"}, health_snapshot={"schema_version": 1, "database": {"readable": True}})

    state = json.loads((tmp_path / "owner_panel" / "state.json").read_text(encoding="utf-8"))
    assert state["schema_version"] == 2
    assert state["running"] is True
    assert state["health"]["database"] == "ok"
    assert state["health"]["state_file"] == "ok"
    assert state["health_snapshot"]["schema_version"] == 1
    assert state["health_snapshot"]["database"]["readable"] is True
    assert any(item["is_owner"] for item in state["recipients"])
    assert "heartbeat_at" in state
    assert state["inbox_depth"] == 0


def test_owner_panel_health_request_is_owner_gated_and_returns_snapshot(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    calls = []
    async def provider():
        calls.append(True)
        return {"schema_version": 1, "database": {"readable": True}}

    class FakeApp:
        bot = object()

    rejected = asyncio.run(owner_panel._handle_request(
        {"type": "health", "owner_id": "901"}, FakeApp(), "900", lambda: "system", None, None,
        health_snapshot_provider=provider,
    ))
    assert rejected["status"] == "rejected"
    assert calls == []

    accepted = asyncio.run(owner_panel._handle_request(
        {"type": "health", "owner_id": "900"}, FakeApp(), "900", lambda: "system", None, None,
        health_snapshot_provider=provider,
    ))
    assert accepted["status"] == "health_ready"
    assert accepted["health_snapshot"]["schema_version"] == 1
    assert calls == [True]


def test_owner_panel_draft_requires_pinned_owner_and_known_private_chat(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    storage.register_private_contact(101, "2026-12-08T10:00:00Z")

    async def fake_ai(system, prompt, temperature=0.7):
        assert "Личный портрет" in prompt
        return "Здравствуй. Я тут кое-что вспомнил."

    class FakeBot:
        sent = []

        async def send_message(self, **kwargs):
            self.sent.append(kwargs)

    class FakeApp:
        bot = FakeBot()

    app = FakeApp()
    request = {
        "type": "draft",
        "owner_id": "900",
        "action_id": "draft-1",
        "target_chat_id": 101,
        "action_type": "message",
        "intention": "Напиши ему и спроси, как дела.",
    }

    rejected = asyncio.run(owner_panel._handle_request(
        {**request, "owner_id": "901"}, app, "900", lambda: "system", fake_ai, lambda *_: None
    ))
    assert rejected["status"] == "rejected"

    storage.save_person_profile(101, "Путник", "Личный портрет: любит карты.", "2026-12-08T12:00:00Z")
    drafted = asyncio.run(owner_panel._handle_request(
        request, app, "900", lambda: "system", fake_ai, lambda *_: None
    ))
    assert drafted["status"] == "draft_ready"
    assert drafted["draft_text"] == "Здравствуй. Я тут кое-что вспомнил."


def test_owner_panel_approval_is_idempotent(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    storage.register_private_contact(101, "2026-12-08T10:00:00Z")
    with storage.connect() as db:
        db.execute(
            "INSERT INTO owner_panel_actions "
            "(action_id,owner_id,target_chat_id,action_type,intention,draft_text,status,created_at,updated_at) "
            "VALUES('draft-2','900',101,'message','поздороваться','Привет.','draft_ready',?,?)",
            ("2026-12-08T12:00:00Z", "2026-12-08T12:00:00Z"),
        )

    class FakeBot:
        def __init__(self):
            self.sent = []

        async def send_message(self, **kwargs):
            self.sent.append(kwargs)

    class FakeApp:
        def __init__(self):
            self.bot = FakeBot()

    app = FakeApp()
    approve = {
        "type": "approve",
        "owner_id": "900",
        "action_id": "draft-2",
    }
    first = asyncio.run(owner_panel._handle_request(
        approve, app, "900", lambda: "system", None, lambda *_: None
    ))
    second = asyncio.run(owner_panel._handle_request(
        approve, app, "900", lambda: "system", None, lambda *_: None
    ))

    assert first["status"] == "sent"
    assert second["status"] == "rejected"
    assert len(app.bot.sent) == 1
    assert app.bot.sent[0]["chat_id"] == 101



def test_event_draft_creates_persistent_calendar_entry_and_invitation(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    setup_database(tmp_path, monkeypatch)
    storage.register_private_contact(101, "2026-12-08T10:00:00Z")

    async def fake_ai(system, prompt, temperature=0.7):
        assert "ПАРАМЕТРЫ СОБЫТИЯ" in prompt
        assert "+0200" in prompt
        assert "Соляной ряд" in prompt
        return "Приходи завтра на Соляной ряд. Буду ждать."

    class FakeBot:
        def __init__(self):
            self.sent = []

        async def send_message(self, **kwargs):
            self.sent.append(kwargs)

    class FakeApp:
        def __init__(self):
            self.bot = FakeBot()

    app = FakeApp()
    now = datetime.now(timezone.utc)
    local_zone = timezone(timedelta(hours=2))
    event_at = (now.astimezone(local_zone) + timedelta(days=3)).isoformat()
    request = {
        "type": "draft",
        "owner_id": "900",
        "action_id": "event-1",
        "target_chat_id": 101,
        "action_type": "event",
        "intention": "Встретиться и обсудить найденную старую карту.",
        "event_at": event_at,
        "event_location": "Соляной ряд",
    }
    drafted = asyncio.run(owner_panel._handle_request(
        request, app, "900", lambda: "system", fake_ai, lambda *_: None
    ))
    assert drafted["status"] == "draft_ready"

    approved = asyncio.run(owner_panel._handle_request(
        {"type": "approve", "owner_id": "900", "action_id": "event-1"},
        app, "900", lambda: "system", None, lambda *_: None
    ))
    assert approved["status"] == "sent"
    assert len(app.bot.sent) == 1

    events = owner_panel.get_owner_panel_calendar()
    assert len(events) == 1
    assert events[0]["event_id"] == "event-event-1"
    assert events[0]["event_location"] == "Соляной ряд"
    assert events[0]["status"] == "invitation_sent"
    assert events[0]["world_day_index"] >= 2
    # Creating a future event must not advance Skaz's current travel/location state.
    assert storage.get_skaz_world_state()["location_day"] == 0


def test_scheduled_owner_message_waits_then_delivers_once(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    setup_database(tmp_path, monkeypatch)
    storage.register_private_contact(101, "2026-12-08T10:00:00Z")

    async def fake_ai(system, prompt, temperature=0.7):
        return "Здравствуй. Я напомнил о себе."

    class FakeBot:
        def __init__(self):
            self.sent = []

        async def send_message(self, **kwargs):
            self.sent.append(kwargs)

    class FakeApp:
        def __init__(self):
            self.bot = FakeBot()

    app = FakeApp()
    now = datetime.now(timezone.utc)
    delivery = now + timedelta(minutes=5)
    request = {
        "type": "draft",
        "owner_id": "900",
        "action_id": "scheduled-1",
        "target_chat_id": 101,
        "action_type": "message",
        "intention": "Напиши коротко и дружелюбно.",
        "deliver_at": delivery.isoformat(),
    }
    drafted = asyncio.run(owner_panel._handle_request(
        request, app, "900", lambda: "system", fake_ai, lambda *_: None
    ))
    assert drafted["status"] == "draft_ready"

    approved = asyncio.run(owner_panel._handle_request(
        {"type": "approve", "owner_id": "900", "action_id": "scheduled-1"},
        app, "900", lambda: "system", None, lambda *_: None
    ))
    assert approved["status"] == "scheduled"
    assert app.bot.sent == []

    due = asyncio.run(owner_panel._deliver_due_actions(
        app, "900", lambda *_: None, now=delivery + timedelta(seconds=1)
    ))
    assert due["status"] == "sent"
    assert len(app.bot.sent) == 1
    again = asyncio.run(owner_panel._deliver_due_actions(
        app, "900", lambda *_: None, now=delivery + timedelta(minutes=1)
    ))
    assert again == {}
    assert len(app.bot.sent) == 1


def test_world_calendar_marks_due_without_claiming_attendance(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    setup_database(tmp_path, monkeypatch)
    event_at = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    with storage.connect() as db:
        db.execute(
            "INSERT INTO owner_panel_events "
            "(event_id,action_id,owner_id,target_chat_id,title,description,event_at,event_location,"
            "world_day_index,status,created_at,updated_at) "
            "VALUES('ev-1','act-1','900',101,'Встреча','Описание',?,'Таверна',0,'invitation_sent',?,?)",
            (event_at, event_at, event_at),
        )

    entries = owner_panel.advance_owner_panel_events(0)
    assert len(entries) == 1
    assert "факт встречи" in entries[0]["summary"]
    assert owner_panel.get_owner_panel_calendar()[0]["status"] == "due"
    assert owner_panel.advance_owner_panel_events(0) == []



def test_late_event_delivery_expires_calendar_entry_without_sending(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    setup_database(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc)
    past = (now - timedelta(minutes=1)).isoformat()
    with storage.connect() as db:
        db.execute(
            "INSERT INTO owner_panel_actions "
            "(action_id,owner_id,target_chat_id,action_type,intention,draft_text,status,event_at,"
            "event_location,deliver_at,created_at,updated_at) "
            "VALUES('late-event','900',101,'event','Встреча','Приходи.','scheduled',?,'Таверна',?,?,?)",
            (past, past, past, past),
        )
        db.execute(
            "INSERT INTO owner_panel_events "
            "(event_id,action_id,owner_id,target_chat_id,title,description,event_at,event_location,"
            "world_day_index,status,created_at,updated_at) "
            "VALUES('event-late','late-event','900',101,'Встреча','Приходи.',?,'Таверна',0,'due',?,?)",
            (past, past, past),
        )

    class FakeBot:
        def __init__(self):
            self.sent = []

        async def send_message(self, **kwargs):
            self.sent.append(kwargs)

    class FakeApp:
        def __init__(self):
            self.bot = FakeBot()

    app = FakeApp()
    result = asyncio.run(owner_panel._deliver_action(
        "late-event", app, "900", lambda *_: None
    ))

    assert result["status"] == "cancelled"
    assert app.bot.sent == []
    assert owner_panel._action_row("late-event")["status"] == "cancelled"
    calendar = owner_panel.get_owner_panel_calendar()
    event = next(item for item in calendar if item["action_id"] == "late-event")
    assert event["status"] == "expired"

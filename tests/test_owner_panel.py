import asyncio

import owner_panel
import storage


def setup_database(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "owner_panel.db")
    storage.init_db()
    owner_panel._ensure_schema()


def test_private_recipient_list_excludes_owner_groups_and_quiet_contacts(tmp_path, monkeypatch):
    setup_database(tmp_path, monkeypatch)
    storage.register_private_contact(101, "2026-12-08T10:00:00Z")
    storage.register_private_contact(202, "2026-12-08T11:00:00Z")
    storage.set_private_contact_enabled(202, False)
    storage.save_person_profile(101, "Лис", "Личный портрет", "2026-12-08T12:00:00Z")

    recipients = owner_panel._list_private_recipients(900)

    assert recipients == [{
        "chat_id": 101,
        "name": "Лис",
        "last_seen": "2026-12-08T10:00:00Z",
        "private_chat_open": True,
    }]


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

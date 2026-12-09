import os
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage


def test_connection_context_manager_closes_handle_and_rolls_back_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "connection_lifecycle.db")
    connection = None
    try:
        with storage.connect() as connection:
            # sqlite3 implicitly begins transactions for DML, not DDL.
            # Begin explicitly so both schema creation and the insert roll back.
            connection.execute("BEGIN")
            connection.execute("CREATE TABLE lifecycle(value TEXT)")
            connection.execute("INSERT INTO lifecycle(value) VALUES('uncommitted')")
            raise RuntimeError("force rollback")
    except RuntimeError:
        pass

    assert connection is not None
    try:
        connection.execute("SELECT 1")
        assert False, "connection should be closed when its context exits"
    except sqlite3.ProgrammingError:
        pass

    with storage.connect() as reopened:
        assert reopened.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='lifecycle'"
        ).fetchone() is None


def test_storage_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "test.db")
    storage.init_db()

    with storage.connect() as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        assert connection.execute("PRAGMA busy_timeout").fetchone()[0] == storage.BUSY_TIMEOUT_MS

    chat_id = -100123
    user_id = 42
    assert storage.is_enabled(chat_id) is False

    storage.set_enabled(chat_id, True)
    assert storage.is_enabled(chat_id) is True
    storage.set_memory_consent(chat_id, user_id, True, "2026-12-03T11:00:00+00:00")

    storage.save_message(chat_id, user_id, "Путник", "Проверочная реплика", 7, "2026-12-03T12:00:00+00:00")
    assert storage.count_unanalysed(chat_id) == 1

    rows = storage.get_recent_messages(chat_id, 10, only_unanalysed=True)
    assert len(rows) == 1
    assert rows[0]["message"] == "Проверочная реплика"

    storage.save_profile(chat_id, user_id, "Путник", "Портрет")
    assert storage.get_profile(chat_id, user_id) == "Портрет"

    storage.save_group_summary(chat_id, "Первая запись летописи")
    assert storage.get_group_summary(chat_id) == "Первая запись летописи"

    storage.mark_analysed([rows[0]["id"]])
    assert storage.count_unanalysed(chat_id) == 0


def test_group_memory_round_trip_and_member_forget(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "memory.db")
    storage.init_db()
    chat_id = -100777
    storage.set_memory_consent(chat_id, 11, True, "2026-12-03T11:00:00+00:00")
    storage.set_memory_consent(chat_id, 22, True, "2026-12-03T11:00:00+00:00")
    storage.save_message(chat_id, 11, "Аня", "сообщение Ани", 101, "2026-12-03T12:00:00+00:00")
    storage.save_message(chat_id, 22, "Борис", "сообщение Бориса", 102, "2026-12-03T12:01:00+00:00")
    storage.save_profile(chat_id, 11, "Аня", "портрет Ани")
    storage.save_profile(chat_id, 22, "Борис", "портрет Бориса")
    memory = {
        "events": [{"text": "Вместе выбрали название таверны", "participants": ["Аня", "Борис"],
                    "status": "confirmed", "evidence_ids": ["101", "102"]}],
        "running_jokes": [], "shared_facts": [], "open_threads": [],
    }
    storage.save_group_memory(chat_id, memory, "2026-12-03T12:02:00+00:00")
    storage.save_group_summary(chat_id, "Общая летопись")
    assert storage.get_group_memory(chat_id)["events"][0]["text"] == "Вместе выбрали название таверны"

    deleted = storage.forget_user_data(chat_id, 11)
    assert deleted == 1
    assert storage.get_memory_revision_count(chat_id) == 0
    assert storage.get_profile(chat_id, 11) is None
    assert storage.get_profile(chat_id, 22) is None
    assert storage.get_group_memory(chat_id)["events"] == []
    assert storage.get_group_summary(chat_id) is None
    remaining = storage.get_recent_messages(chat_id, 10, only_unanalysed=True)
    assert [row["user_id"] for row in remaining] == [22]



def test_imported_messages_are_idempotent_and_searchable(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "import.db")
    storage.init_db()
    chat_id = -100555
    storage.set_enabled(chat_id, True)
    storage.set_memory_consent(chat_id, 99, True, "2025-04-30T00:00:00+00:00")
    rows = [{
        "telegram_message_id": 7001,
        "user_id": 99,
        "display_name": "Китан",
        "message": "Мы обсуждали странную лампу цвета синего пламени",
        "created_at": "2025-05-01T12:00:00",
    }]
    assert storage.import_messages(chat_id, rows) == 1
    assert storage.import_messages(chat_id, rows) == 0
    found = storage.search_messages(chat_id, "лампу синего пламени")
    assert len(found) == 1
    assert found[0]["telegram_message_id"] == 7001
    assert found[0]["analysed"] == 1



def test_archive_search_normalizes_russian_endings_and_ignores_filler(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "search.db")
    storage.init_db()
    storage.set_memory_consent(-100222, 1, True, "2024-12-31T00:00:00+00:00")
    storage.import_messages(-100222, [{
        "telegram_message_id": 8001,
        "user_id": 1,
        "display_name": "Китан",
        "message": "Мы обсуждали странную лампу цвета синего пламени",
        "created_at": "2025-01-01T10:00:00",
    }])
    found = storage.search_messages(-100222, "что мы обсуждали про лампу?")
    assert len(found) == 1
    assert found[0]["telegram_message_id"] == 8001
    assert storage.search_messages(-100222, "что как где") == []
    assert storage.search_messages(-100222, "МЫ ОБСУЖДАЛИ")



def test_chat_stats_report_archive_range_and_pending_count(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "stats.db")
    storage.init_db()
    chat_id = -100333
    storage.save_message(chat_id, 1, "Аня", "Первое", 1, "2025-01-01T10:00:00+00:00")
    storage.save_message(chat_id, 2, "Борис", "Второе", 2, "2025-01-02T10:00:00+00:00")
    stats = storage.get_chat_stats(chat_id)
    assert stats["messages"] == 2
    assert stats["participants"] == 2
    assert stats["pending"] == 2
    assert stats["first_message"].startswith("2025-01-01")
    assert stats["last_message"].startswith("2025-01-02")



def test_group_memory_revisions_and_evidence_lookup(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "memory_revisions.db")
    storage.init_db()
    chat_id = -100991
    storage.set_memory_consent(chat_id, 7, True, "2025-01-31T00:00:00")
    storage.save_message(chat_id, 7, "Китан", "Мы нашли старый ключ у таверны", 901, "2025-02-01T10:00:00")
    first = {"events": [{"text": "Нашли старый ключ", "participants": ["Китан"],
                         "status": "confirmed", "evidence_ids": ["901"]}]}
    storage.save_group_memory(chat_id, first, "2025-02-01T10:01:00")
    storage.save_group_memory(chat_id, first, "2025-02-01T10:02:00")
    second = {"events": first["events"], "preferences": [{"text": "Любят загадки"}]}
    storage.save_group_memory(chat_id, second, "2025-02-02T10:00:00")

    assert storage.get_memory_revision_count(chat_id) == 2
    evidence = storage.get_messages_by_telegram_ids(chat_id, ["901", "999"])
    assert len(evidence) == 1
    assert evidence[0]["message"] == "Мы нашли старый ключ у таверны"


def test_private_contact_can_pause_and_resume_proactive_messages(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "private_contacts.db")
    storage.init_db()
    chat_id = 12345

    storage.register_private_contact(chat_id, "2026-12-03T10:00:00+00:00")
    assert [row["chat_id"] for row in storage.get_private_contacts()] == [chat_id]

    storage.set_private_contact_enabled(chat_id, False)
    assert storage.get_private_contacts() == []

    # Ordinary incoming messages update activity but must not silently opt
    # someone back into proactive messages after they used /quiet.
    storage.register_private_contact(chat_id, "2026-12-03T11:00:00+00:00")
    assert storage.get_private_contacts() == []

    storage.set_private_contact_enabled(chat_id, True, "2026-12-03T12:00:00+00:00")
    contacts = storage.get_private_contacts()
    assert len(contacts) == 1
    assert contacts[0]["chat_id"] == chat_id
    assert contacts[0]["last_user_at"] == "2026-12-03T12:00:00+00:00"


def test_preferred_names_are_persistent_editable_and_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "preferred_names.db")
    storage.init_db()

    assert storage.get_preferred_name(101) is None
    assert storage.set_preferred_name(101, "Валера", "2026-12-04T00:00:00Z") == "Валера"
    assert storage.get_preferred_name(101) == "Валера"
    assert storage.get_preferred_name(202) is None

    storage.set_preferred_name(101, "Старый Кот", "2026-12-04T00:01:00Z")
    assert storage.get_preferred_name(101) == "Старый Кот"
    assert storage.clear_preferred_name(101) is True
    assert storage.clear_preferred_name(101) is False
    assert storage.get_preferred_name(101) is None



def test_memory_is_always_enabled_and_cannot_be_toggled_off(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "memory_defaults.db")
    storage.init_db()
    chat_id, user_id = -100900, 501

    assert storage.ensure_memory_default(chat_id, user_id, True, "2026-12-04T10:00:00Z")
    assert storage.has_memory_consent(chat_id, user_id) is True

    storage.set_memory_consent(chat_id, user_id, False, "2026-12-04T11:00:00Z")
    assert storage.ensure_memory_default(chat_id, user_id, True, "2026-12-04T12:00:00Z") is True
    assert storage.has_memory_consent(chat_id, user_id) is True
    storage.init_db()
    assert storage.has_memory_consent(chat_id, user_id) is True

    storage.set_memory_consent(chat_id, user_id, True, "2026-12-04T13:00:00Z")
    assert storage.ensure_memory_default(chat_id, user_id, True, "2026-12-04T14:00:00Z")
    assert storage.has_memory_consent(chat_id, user_id) is True


def test_memory_migration_reenables_legacy_disabled_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "legacy_memory.db")
    with storage.connect() as connection:
        connection.execute(
            "CREATE TABLE memory_consents(chat_id INTEGER NOT NULL,user_id INTEGER NOT NULL,"
            "enabled INTEGER NOT NULL DEFAULT 0,updated_at TEXT NOT NULL,PRIMARY KEY(chat_id,user_id))"
        )
        connection.execute(
            "INSERT INTO memory_consents(chat_id,user_id,enabled,updated_at) VALUES(-1001,77,0,'2026-12-01T00:00:00Z')"
        )
    storage.init_db()
    assert storage.has_memory_consent(-1001, 77) is True
    assert storage.ensure_memory_default(-1001, 77, True, "2026-12-04T00:00:00Z")
    assert storage.has_memory_consent(-1001, 77) is True


def test_person_memory_joins_private_and_group_chats_by_telegram_user_id(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "cross_chat.db")
    storage.init_db()
    user_id = 777
    private_chat, group_chat = user_id, -100777

    storage.ensure_memory_default(private_chat, user_id, True, "2026-12-04T10:00:00Z")
    storage.ensure_memory_default(group_chat, user_id, True, "2026-12-04T10:00:00Z")
    storage.save_message(private_chat, user_id, "Лис", "В личке рассказал про любовь к старым картам", 1, "2026-12-04T10:01:00Z")
    storage.save_message(group_chat, user_id, "Лис", "В группе пошутил про карты и компас", 2, "2026-12-04T10:02:00Z")

    rows = storage.get_person_messages(user_id, limit=20)
    assert [row["chat_id"] for row in rows] == [private_chat, group_chat]
    assert storage.count_person_unanalysed(user_id) == 2

    storage.save_person_profile(
        user_id, "Лис", "Личный портрет: любит карты.",
        "2026-12-04T10:03:00Z", group_profile="Общий портрет: любит карты и шутит про компас.",
    )
    assert "Личный портрет" in storage.get_person_profile(user_id)
    assert "Общий портрет" in storage.get_person_profile(user_id, for_group=True)
    group_profiles = storage.get_group_person_profiles(group_chat)
    assert len(group_profiles) == 1
    assert group_profiles[0]["user_id"] == user_id
    assert "Общий портрет" in group_profiles[0]["group_profile"]

    storage.mark_person_messages_analysed(user_id)
    assert storage.count_person_unanalysed(user_id) == 0


def test_forget_person_data_removes_history_and_allows_fresh_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "forget_person.db")
    storage.init_db()
    user_id = 888
    private_chat, group_chat = user_id, -100888
    storage.ensure_memory_default(private_chat, user_id, True, "2026-12-04T10:00:00Z")
    storage.ensure_memory_default(group_chat, user_id, True, "2026-12-04T10:00:00Z")
    storage.save_message(private_chat, user_id, "Путник", "Личная запись", 1, "2026-12-04T10:01:00Z")
    storage.save_message(group_chat, user_id, "Путник", "Групповая запись", 2, "2026-12-04T10:02:00Z")
    storage.save_person_profile(user_id, "Путник", "личное", "2026-12-04T10:03:00Z", "общее")

    assert storage.forget_person_data(user_id) == 2
    assert storage.get_person_profile(user_id) is None
    assert storage.get_person_messages(user_id) == []
    assert storage.has_memory_consent(private_chat, user_id) is False
    assert storage.has_memory_consent(group_chat, user_id) is False
    storage.ensure_memory_default(private_chat, user_id, True, "2026-12-04T12:00:00Z")
    assert storage.has_memory_consent(private_chat, user_id) is True



def test_group_enable_backfills_and_reenables_all_members(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "group_backfill.db")
    storage.init_db()
    chat_id = -1001234
    storage.save_message(chat_id, 10, "Аня", "Старая запись Ани", 1, "2026-12-01T10:00:00+00:00")
    storage.save_message(chat_id, 20, "Борис", "Старая запись Бориса", 2, "2026-12-01T11:00:00+00:00")
    storage.set_memory_consent(chat_id, 20, False, "2026-12-02T10:00:00+00:00")

    assert storage.enable_chat_memory_for_existing_members(chat_id, "2026-12-04T10:00:00+00:00") == 2
    assert storage.has_memory_consent(chat_id, 10) is True
    assert storage.has_memory_consent(chat_id, 20) is True
    assert [row["user_id"] for row in storage.get_recent_messages(chat_id, 10)] == [10]


def test_group_proactive_schedule_only_lists_enabled_group_chats(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "group_proactive.db")
    storage.init_db()
    group_chat, private_chat = -1005678, 5678
    storage.set_enabled(group_chat, True)
    storage.set_enabled(private_chat, True)
    storage.ensure_memory_default(group_chat, 1, True, "2026-12-04T10:00:00+00:00")
    storage.save_message(group_chat, 1, "Лис", "Обсуждаем странный компас", 1, "2026-12-04T10:01:00+00:00")
    storage.ensure_memory_default(private_chat, private_chat, True, "2026-12-04T10:00:00+00:00")
    storage.save_message(private_chat, private_chat, "Лис", "Личное сообщение", 2, "2026-12-04T10:02:00+00:00")

    groups = storage.get_enabled_group_chats()
    assert [row["chat_id"] for row in groups] == [group_chat]
    storage.mark_group_proactive_sent(group_chat, "2026-12-04T12:00:00+00:00", "А вы знали?")
    assert storage.get_enabled_group_chats()[0]["last_message"] == "А вы знали?"



def test_skaz_replies_are_linked_to_the_person_across_chats_without_cross_user_leaks(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "person_replies.db")
    storage.init_db()
    user_id = 700
    other_user_id = 701
    private_chat, group_chat = user_id, -100700
    cutoff = "2026-12-04T10:00:00Z"

    storage.ensure_memory_default(private_chat, user_id, True, cutoff)
    storage.ensure_memory_default(group_chat, user_id, True, cutoff)
    storage.ensure_memory_default(group_chat, other_user_id, True, cutoff)

    # Old and unattributed replies remain in the chat diary but are not
    # incorrectly attached to a person's private relationship history.
    storage.save_skaz_diary(private_chat, "Старый ответ", "2026-12-04T09:59:00Z", user_id=user_id)
    storage.save_skaz_diary(private_chat, "Ответ в личке", "2026-12-04T10:01:00Z", user_id=user_id)
    storage.save_skaz_diary(group_chat, "Ответ этому участнику в группе", "2026-12-04T10:02:00Z", user_id=user_id)
    storage.save_skaz_diary(group_chat, "Ответ другому участнику", "2026-12-04T10:03:00Z", user_id=other_user_id)
    storage.save_skaz_diary(group_chat, "Общее сообщение Сказа", "2026-12-04T10:04:00Z")

    replies = storage.get_person_skaz_replies(user_id)
    assert [row["reply"] for row in replies] == [
        "Ответ в личке",
        "Ответ этому участнику в группе",
    ]
    assert [row["chat_id"] for row in replies] == [private_chat, group_chat]
    assert all(row["id"] is not None for row in replies)
    assert [row["reply"] for row in storage.get_person_skaz_replies(other_user_id)] == [
        "Ответ другому участнику"
    ]
    assert len(storage.get_chat_diary(group_chat)) == 3


def test_skaz_diary_user_id_migration_preserves_existing_replies(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "old_diary.db")
    with storage.connect() as connection:
        connection.execute(
            "CREATE TABLE skaz_diary(id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "chat_id INTEGER NOT NULL, reply TEXT NOT NULL, created_at TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO skaz_diary(chat_id,reply,created_at) VALUES(?,?,?)",
            (123, "Старый ответ", "2026-12-03T10:00:00Z"),
        )

    storage.init_db()
    with storage.connect() as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(skaz_diary)")}
        old_reply = connection.execute("SELECT reply,user_id FROM skaz_diary").fetchone()
    assert "user_id" in columns
    assert old_reply["reply"] == "Старый ответ"
    assert old_reply["user_id"] is None



def test_skaz_life_choice_resolution_is_one_way_and_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "life_choice.db")
    storage.init_db()
    options = [
        {"key": "1", "label": "Остаться в городе", "consequence": "Сказ остаётся в Кагалоте.", "focus_project": "repair"},
        {"key": "2", "label": "Уйти в дорогу", "consequence": "Сказ отправляется на тракт.", "focus_project": "travel"},
    ]
    choice = storage.create_skaz_life_choice(
        12, "Куда направиться?", options, "2026-12-08T17:00:00Z"
    )
    first = storage.resolve_skaz_life_choice(
        choice["id"], "2", "2026-12-08T17:01:00Z"
    )
    second = storage.resolve_skaz_life_choice(
        choice["id"], "1", "2026-12-08T17:02:00Z"
    )
    restored = storage.get_skaz_life_choice(choice["id"])

    assert first is not None
    assert first["selected_key"] == "2"
    assert first["consequence"] == "Сказ отправляется на тракт."
    assert second is None
    assert restored["status"] == "chosen"
    assert restored["selected_key"] == "2"
    assert restored["focus_project"] == "travel"
    assert restored["resolved_at"] == "2026-12-08T17:01:00Z"


def test_skaz_life_ledger_is_immutable_and_chronological(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "life_ledger.db")
    storage.init_db()
    first = storage.save_skaz_life_ledger(
        3,
        [{"kind": "daily", "summary": "Сказ переждал дождь у старого моста"},
         {"kind": "meeting", "summary": "Поговорил с Ремом"}],
        "2026-12-04T10:00:00Z",
    )
    repeated = storage.save_skaz_life_ledger(
        3, [{"kind": "daily", "summary": "Эту запись нельзя переписывать"}],
        "2026-12-04T11:00:00Z",
    )
    storage.save_skaz_life_ledger(
        4, [{"kind": "project", "summary": "Починил застёжку дорожной сумки"}],
        "2026-12-05T10:00:00Z",
    )
    rows = storage.get_skaz_life_ledger(limit=5)
    assert first == repeated
    assert [row["day_index"] for row in rows] == [3, 4]
    assert rows[0]["entries"][0]["summary"] == "Сказ переждал дождь у старого моста"


def test_person_continuity_is_versioned_and_deleted_with_person_data(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "person_continuity.db")
    storage.init_db()
    memory = {
        "open_threads": [
            {"text": "Проверить память на телефоне", "status": "open", "evidence_ids": ["12"]}
        ],
        "commitments": [],
        "unresolved_questions": [],
        "preferences": [],
        "corrections": [],
    }
    storage.save_person_profile(42, "Путник", "Портрет", "2026-12-08T10:00:00Z", continuity=memory)
    assert storage.get_person_continuity(42) == memory
    assert storage.get_person_memory_revision_count(42) == 1

    storage.save_person_profile(42, "Путник", "Портрет", "2026-12-08T10:01:00Z", continuity=memory)
    assert storage.get_person_memory_revision_count(42) == 1

    updated = {**memory, "commitments": [
        {"text": "Подготовить архив логов", "status": "open", "evidence_ids": ["13"]}
    ]}
    storage.save_person_profile(42, "Путник", "Обновлённый портрет", "2026-12-08T10:02:00Z", continuity=updated)
    assert storage.get_person_memory_revision_count(42) == 2
    revisions = storage.get_person_memory_revisions(42)
    assert revisions[-1]["memory"]["private_context"] == "Обновлённый портрет"
    assert revisions[-1]["memory"]["continuity"] == updated

    assert storage.forget_person_data(42) == 0
    assert storage.get_person_continuity(42) == {}
    assert storage.get_person_memory_revision_count(42) == 0



def test_chat_archive_records_merge_messages_and_replies_without_telegram_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "chat_archive.db")
    storage.init_db()
    chat_id = -1004242
    storage.set_memory_consent(chat_id, 11, True, "2026-12-01T00:00:00+00:00")
    storage.set_memory_consent(chat_id, 22, True, "2026-12-01T00:00:00+00:00")
    storage.save_message(chat_id, 11, "Аня", "Привет, Сказ", 9001, "2026-12-08T10:00:00+00:00")
    storage.save_skaz_diary(chat_id, "И тебе доброго дня.", "2026-12-08T10:00:02+00:00", user_id=11)
    storage.save_message(chat_id, 22, "Борис", "Мы тоже здесь", 9002, "2026-12-08T10:00:03+00:00")
    storage.save_skaz_diary(chat_id, "Вижу. Не шумите у двери.", "2026-12-08T10:00:05+00:00", user_id=22)

    records = storage.get_chat_archive_records(chat_id)
    assert [row["role"] for row in records] == ["user", "assistant", "user", "assistant"]
    assert [row["speaker"] for row in records] == ["Аня", "Сказ", "Борис", "Сказ"]
    assert [row["text"] for row in records] == [
        "Привет, Сказ", "И тебе доброго дня.", "Мы тоже здесь", "Вижу. Не шумите у двери."
    ]
    assert all("telegram_message_id" not in row and "user_id" not in row for row in records)


def test_chat_archive_excludes_messages_outside_current_memory_period(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "chat_archive_scope.db")
    storage.init_db()
    chat_id = 123456
    storage.set_memory_consent(chat_id, 77, True, "2026-12-08T12:00:00+00:00")
    storage.save_message(chat_id, 77, "Путник", "Старая запись", 1, "2026-12-08T11:00:00+00:00")
    storage.save_message(chat_id, 77, "Путник", "Новая запись", 2, "2026-12-08T12:01:00+00:00")
    storage.save_skaz_diary(chat_id, "Старый ответ", "2026-12-08T11:30:00+00:00", user_id=77)
    storage.save_skaz_diary(chat_id, "Новый ответ", "2026-12-08T12:02:00+00:00", user_id=77)

    records = storage.get_chat_archive_records(chat_id)
    assert [row["text"] for row in records] == ["Новая запись", "Новый ответ"]



def test_chat_archive_upload_throttle_persists_between_restarts(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "chat_archive_throttle.db")
    storage.init_db()
    chat_id = -1009001
    assert storage.get_chat_archive_last_upload(chat_id) == 0.0
    storage.set_chat_archive_last_upload(chat_id, 1796724000.5)
    assert storage.get_chat_archive_last_upload(chat_id) == 1796724000.5
    storage.set_chat_archive_last_upload(chat_id, 1796724600.5)
    assert storage.get_chat_archive_last_upload(chat_id) == 1796724600.5



def test_memory_survives_database_reopen_with_evidence_and_chat_boundaries(tmp_path, monkeypatch):
    """A fresh SQLite connection and schema init must recover durable memory."""
    database = tmp_path / "restart_memory.db"
    monkeypatch.setattr(storage, "DB", database)
    storage.init_db()

    private_chat, group_chat, other_chat = 444, -100444, -100999
    user_id, other_user_id = 44, 99
    stamp = "2026-12-08T14:00:00+00:00"

    for chat_id, member_id in (
        (private_chat, user_id),
        (group_chat, user_id),
        (group_chat, other_user_id),
        (other_chat, other_user_id),
    ):
        storage.ensure_memory_default(chat_id, member_id, True, stamp)

    storage.save_message(
        private_chat, user_id, "Путник",
        "Я обещал проверить старую карту после работы", 4401,
        "2026-12-08T14:01:00+00:00",
    )
    storage.save_message(
        group_chat, user_id, "Путник",
        "На карте отмечен заброшенный мост", 4402,
        "2026-12-08T14:02:00+00:00",
    )
    storage.save_message(
        group_chat, other_user_id, "Другой путник",
        "Я только слышал слух о мосте", 9901,
        "2026-12-08T14:03:00+00:00",
    )
    storage.save_message(
        other_chat, other_user_id, "Другой путник",
        "Это отдельный разговор", 9902,
        "2026-12-08T14:04:00+00:00",
    )

    continuity = {
        "open_threads": [{
            "text": "Вернуться к проверке старой карты",
            "status": "open",
            "source_type": "direct_statement",
            "confidence": "confirmed",
            "evidence_ids": ["4401"],
        }],
        "commitments": [{
            "text": "Проверить карту после работы",
            "status": "open",
            "source_type": "promise",
            "confidence": "confirmed",
            "evidence_ids": ["4401"],
        }],
        "unresolved_questions": [],
        "preferences": [],
        "corrections": [{
            "text": "Сведения о мосте в группе пока только слух",
            "source_type": "hearsay",
            "confidence": "unverified",
            "evidence_ids": ["9901"],
        }],
    }
    storage.save_person_profile(
        user_id, "Путник", "Личный профиль: любит старые карты.",
        "2026-12-08T14:05:00+00:00",
        group_profile="Общий профиль: обсуждает карты и дороги.",
        continuity=continuity,
    )
    group_memory = {
        "events": [{
            "text": "На карте отмечен заброшенный мост",
            "status": "unverified",
            "source_type": "group_message",
            "confidence": "reported",
            "participants": ["Путник"],
            "evidence_ids": ["4402"],
        }],
        "running_jokes": [],
        "shared_facts": [],
        "open_threads": [],
    }
    storage.save_group_memory(group_chat, group_memory, "2026-12-08T14:06:00+00:00")
    storage.set_chat_archive_last_upload(group_chat, 1796740000.0)

    # Close every live connection, then initialize the same database as a
    # newly started application process would.
    connection = storage.connect()
    connection.close()
    storage.init_db()

    restored = storage.get_person_continuity(user_id)
    assert restored == continuity
    assert storage.get_person_memory_revision_count(user_id) == 1
    assert storage.get_person_profile(user_id) == "Личный профиль: любит старые карты."
    assert storage.get_person_profile(user_id, for_group=True) == (
        "Общий профиль: обсуждает карты и дороги."
    )
    assert storage.get_group_memory(group_chat)["events"] == group_memory["events"]
    assert storage.get_memory_revision_count(group_chat) == 1
    assert storage.get_chat_archive_last_upload(group_chat) == 1796740000.0

    person_messages = storage.get_person_messages(user_id, limit=20)
    assert [row["telegram_message_id"] for row in person_messages] == [4401, 4402]
    assert all(row["user_id"] == user_id for row in person_messages)
    assert storage.get_person_messages(other_user_id, limit=20)[-1]["telegram_message_id"] == 9902

    evidence = storage.get_messages_by_telegram_ids(group_chat, ["4402", "9901"])
    assert [row["telegram_message_id"] for row in evidence] == [4402, 9901]
    assert storage.get_person_memory_revisions(user_id)[0]["memory"]["continuity"] == continuity

    # Re-running schema initialization must be idempotent and leave the file healthy.
    storage.init_db()
    with storage.connect() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert storage.get_person_continuity(user_id) == continuity


def test_person_profile_schema_migration_preserves_existing_profile(tmp_path, monkeypatch):
    """Additive schema migration must retain profile data from an older app version."""
    monkeypatch.setattr(storage, "DB", tmp_path / "legacy_person_profile.db")
    with storage.connect() as connection:
        connection.execute(
            "CREATE TABLE person_profiles("
            "user_id INTEGER PRIMARY KEY, display_name TEXT NOT NULL, "
            "profile TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO person_profiles(user_id,display_name,profile,updated_at) "
            "VALUES(?,?,?,?)",
            (515, "Старый знакомый", "Портрет до миграции", "2026-12-01T10:00:00Z"),
        )

    storage.init_db()

    with storage.connect() as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(person_profiles)")}
        row = connection.execute(
            "SELECT display_name,profile,group_profile,continuity_json "
            "FROM person_profiles WHERE user_id=?",
            (515,),
        ).fetchone()
    assert {"group_profile", "continuity_json"} <= columns
    assert row["display_name"] == "Старый знакомый"
    assert row["profile"] == "Портрет до миграции"
    assert row["group_profile"] == ""
    assert row["continuity_json"] == "{}"
    assert storage.get_person_profile(515) == "Портрет до миграции"
    assert storage.get_person_continuity(515) == {}

    continuity = {"open_threads": [], "commitments": [{"text": "Продолжить разговор"}]}
    storage.save_person_profile(
        515, "Старый знакомый", "Обновлённый портрет",
        "2026-12-08T15:00:00Z", group_profile="Безопасный общий контекст",
        continuity=continuity,
    )
    assert storage.get_person_continuity(515) == continuity
    assert storage.get_person_profile(515, for_group=True) == "Безопасный общий контекст"


def test_legacy_message_schema_migration_preserves_messages_and_adds_person_tracking(tmp_path, monkeypatch):
    """Upgrade an older messages table without losing transcript rows."""
    monkeypatch.setattr(storage, "DB", tmp_path / "legacy_messages.db")
    with storage.connect() as connection:
        connection.execute(
            "CREATE TABLE memory_consents("
            "chat_id INTEGER NOT NULL,user_id INTEGER NOT NULL,"
            "enabled INTEGER NOT NULL DEFAULT 0,updated_at TEXT NOT NULL,"
            "PRIMARY KEY(chat_id,user_id))"
        )
        connection.execute(
            "INSERT INTO memory_consents(chat_id,user_id,enabled,updated_at) "
            "VALUES(-100515,515,1,'2026-12-01T00:00:00Z')"
        )
        connection.execute(
            "CREATE TABLE messages("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,chat_id INTEGER NOT NULL,"
            "user_id INTEGER NOT NULL,display_name TEXT NOT NULL,message TEXT NOT NULL,"
            "telegram_message_id INTEGER,created_at TEXT,analysed INTEGER NOT NULL DEFAULT 0)"
        )
        connection.execute(
            "INSERT INTO messages(chat_id,user_id,display_name,message,telegram_message_id,created_at,analysed) "
            "VALUES(-100515,515,'Старый знакомый','Сообщение до обновления',51501,"
            "'2026-12-01T00:01:00Z',1)"
        )

    storage.init_db()

    with storage.connect() as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(messages)")}
        row = connection.execute(
            "SELECT message,analysed,person_analysed FROM messages WHERE telegram_message_id=?",
            (51501,),
        ).fetchone()
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    assert "person_analysed" in columns
    assert row["message"] == "Сообщение до обновления"
    assert row["analysed"] == 1
    assert row["person_analysed"] == 0
    restored = storage.get_person_messages(515, limit=10)
    assert [item["telegram_message_id"] for item in restored] == [51501]



def test_committed_wal_transaction_survives_abrupt_process_exit(tmp_path, monkeypatch):
    """A committed write remains visible after its writer exits without cleanup."""
    data_dir = tmp_path / "child-data"
    data_dir.mkdir()
    monkeypatch.setattr(storage, "DB", data_dir / "group_chronicle.db")
    monkeypatch.setenv("SKAZ_DATA_DIR", str(data_dir))
    repository_root = Path(__file__).resolve().parents[1]
    script = """
import os
import storage
storage.init_db()
connection = storage.connect()
assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2
connection.execute(
    "INSERT INTO skaz_world_state(state_key,state_json,updated_at) VALUES(?,?,?)",
    ("crash-committed", '{"value":"durable"}', "2026-12-08T16:00:00Z"),
)
connection.commit()
os._exit(23)
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=repository_root,
        env=os.environ.copy(),
        check=False,
        timeout=30,
    )
    assert result.returncode == 23

    storage.init_db()
    with storage.connect() as connection:
        assert connection.execute("PRAGMA synchronous").fetchone()[0] == 2
        row = connection.execute(
            "SELECT state_json FROM skaz_world_state WHERE state_key=?",
            ("crash-committed",),
        ).fetchone()
        assert row is not None
        assert row["state_json"] == '{"value":"durable"}'
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_uncommitted_wal_transaction_is_rolled_back_after_abrupt_process_exit(tmp_path, monkeypatch):
    """A killed writer must not expose a partially written transaction."""
    data_dir = tmp_path / "child-data"
    data_dir.mkdir()
    monkeypatch.setattr(storage, "DB", data_dir / "group_chronicle.db")
    monkeypatch.setenv("SKAZ_DATA_DIR", str(data_dir))
    repository_root = Path(__file__).resolve().parents[1]
    script = """
import os
import storage
storage.init_db()
connection = storage.connect()
connection.execute(
    "INSERT INTO skaz_world_state(state_key,state_json,updated_at) VALUES(?,?,?)",
    ("crash-uncommitted", '{"value":"must-rollback"}', "2026-12-08T16:01:00Z"),
)
os._exit(24)
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=repository_root,
        env=os.environ.copy(),
        check=False,
        timeout=30,
    )
    assert result.returncode == 24

    storage.init_db()
    with storage.connect() as connection:
        row = connection.execute(
            "SELECT state_json FROM skaz_world_state WHERE state_key=?",
            ("crash-uncommitted",),
        ).fetchone()
        assert row is None
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"



def test_connection_context_manager_commits_and_closes_successfully(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "connection_commit.db")
    connection = None
    with storage.connect() as connection:
        connection.execute("CREATE TABLE committed(value TEXT)")
        connection.execute("INSERT INTO committed(value) VALUES('saved')")

    assert connection is not None
    try:
        connection.execute("SELECT 1")
        assert False, "connection should be closed after a successful context"
    except sqlite3.ProgrammingError:
        pass

    with storage.connect() as reopened:
        row = reopened.execute("SELECT value FROM committed").fetchone()
        assert row["value"] == "saved"



def test_legacy_world_schema_migrations_preserve_rows_and_additive_defaults(tmp_path, monkeypatch):
    """Upgrade older world tables in place without dropping historical records."""
    monkeypatch.setattr(storage, "DB", tmp_path / "legacy_world.db")
    with storage.connect() as connection:
        connection.execute(
            "CREATE TABLE memory_consents("
            "chat_id INTEGER NOT NULL,user_id INTEGER NOT NULL,"
            "enabled INTEGER NOT NULL DEFAULT 0,updated_at TEXT NOT NULL,"
            "PRIMARY KEY(chat_id,user_id))"
        )
        connection.execute(
            "INSERT INTO memory_consents(chat_id,user_id,enabled,updated_at) "
            "VALUES(-100700,700,0,'2026-01-01T00:00:00Z')"
        )
        connection.execute(
            "CREATE TABLE skaz_npc_relationships("
            "npc_id TEXT PRIMARY KEY,npc_name TEXT NOT NULL,encounters INTEGER NOT NULL,"
            "first_day INTEGER NOT NULL,last_day INTEGER NOT NULL,last_location TEXT NOT NULL,bond TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO skaz_npc_relationships VALUES('innkeeper','Хозяин трактира',3,1,8,'Таверна','знакомый')"
        )
        connection.execute(
            "CREATE TABLE skaz_npc_events("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,npc_id TEXT NOT NULL,npc_name TEXT NOT NULL,"
            "day_index INTEGER NOT NULL,event_type TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,"
            "status TEXT NOT NULL DEFAULT 'pending',created_at TEXT NOT NULL,UNIQUE(npc_id,day_index))"
        )
        connection.execute(
            "INSERT INTO skaz_npc_events(npc_id,npc_name,day_index,event_type,title,body,created_at) "
            "VALUES('innkeeper','Хозяин трактира',8,'rumour','Сломанная вывеска','Нужен новый гвоздь','2026-01-08')"
        )
        connection.execute(
            "CREATE TABLE skaz_diary("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,chat_id INTEGER NOT NULL,reply TEXT NOT NULL,created_at TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO skaz_diary(chat_id,reply,created_at) VALUES(-100700,'Старое обещание','2026-01-08')"
        )
        connection.execute(
            "CREATE TABLE skaz_artifact_consultations("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,chat_id INTEGER NOT NULL,user_id INTEGER NOT NULL,"
            "artifact_id TEXT NOT NULL,prompt_message_id INTEGER NOT NULL,advice TEXT,decision_reply TEXT,"
            "outcome_reply TEXT,status TEXT NOT NULL DEFAULT 'awaiting_advice',"
            "created_at TEXT NOT NULL,updated_at TEXT NOT NULL,decision_day INTEGER,followup_day INTEGER,"
            "UNIQUE(chat_id,prompt_message_id))"
        )
        connection.execute(
            "INSERT INTO skaz_artifact_consultations(chat_id,user_id,artifact_id,prompt_message_id,"
            "advice,status,created_at,updated_at,decision_day,followup_day) "
            "VALUES(-100700,700,'amulet-fragment',701,'Проверь край','considered',"
            "'2026-01-01','2026-01-02',4,7)"
        )

    storage.init_db()

    with storage.connect() as connection:
        consent = connection.execute(
            "SELECT enabled,explicit FROM memory_consents WHERE chat_id=-100700 AND user_id=700"
        ).fetchone()
        relationship = connection.execute(
            "SELECT npc_name,encounters,trust FROM skaz_npc_relationships WHERE npc_id='innkeeper'"
        ).fetchone()
        event = connection.execute(
            "SELECT title,body,location FROM skaz_npc_events WHERE npc_id='innkeeper' AND day_index=8"
        ).fetchone()
        diary = connection.execute(
            "SELECT reply,user_id FROM skaz_diary WHERE chat_id=-100700"
        ).fetchone()
        consultation = connection.execute(
            "SELECT advice,status,decision_type,action_key,world_outcome,action_applied_day "
            "FROM skaz_artifact_consultations WHERE artifact_id='amulet-fragment'"
        ).fetchone()
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    assert tuple(consent) == (1, 0)
    assert tuple(relationship) == ("Хозяин трактира", 3, 0)
    assert tuple(event) == ("Сломанная вывеска", "Нужен новый гвоздь", "")
    assert tuple(diary) == ("Старое обещание", None)
    assert tuple(consultation) == ("Проверь край", "considered", "undetermined", "observe", "", None)

    # Repeated initialization must remain safe and preserve migrated values.
    storage.init_db()
    with storage.connect() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute(
            "SELECT body FROM skaz_npc_events WHERE npc_id='innkeeper' AND day_index=8"
        ).fetchone()[0] == "Нужен новый гвоздь"



def test_person_continuity_and_revision_history_survive_process_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "group_chronicle.db")
    storage.init_db()
    user_id = 909
    first = {
        "open_threads": [
            {"text": "Проверить долговременную память после перезапуска",
             "status": "open", "evidence_ids": ["db:101", "reply:202"]}
        ],
        "commitments": [
            {"text": "Сохранить обещание и вернуться к нему",
             "status": "open", "evidence_ids": ["db:103"]}
        ],
        "advice": [
            {"text": "Попробовать короткую прогулку вечером", "status": "offered",
             "source_kind": "skaz_reply", "evidence_ids": ["reply:202"]}
        ],
        "unresolved_questions": [], "preferences": [], "corrections": [],
        "important_context": [],
    }
    storage.save_person_profile(
        user_id, "Путник", "Личный портрет", "2026-12-08T10:00:00Z",
        group_profile="Безопасный общий портрет", continuity=first,
    )
    second = {
        **first,
        "open_threads": first["open_threads"] + [
            {"text": "Проверить восстановление истории изменений",
             "status": "open", "evidence_ids": ["db:104"]}
        ],
        "advice": first["advice"] + [
            {"text": "Попробовать короткую прогулку вечером", "status": "tried",
             "source_kind": "direct_user", "evidence_ids": ["db:105"]}
        ],
    }
    storage.save_person_profile(
        user_id, "Путник", "Обновлённый личный портрет", "2026-12-08T11:00:00Z",
        group_profile="Обновлённый общий портрет", continuity=second,
    )
    assert storage.get_person_memory_revision_count(user_id) == 2

    # A fresh interpreter opens the same data directory, simulating a bot restart.
    env = dict(os.environ)
    env["SKAZ_DATA_DIR"] = str(tmp_path)
    root = str(Path(__file__).resolve().parents[1])
    env["PYTHONPATH"] = root + os.pathsep + env.get("PYTHONPATH", "")
    script = (
        "import json, storage; "
        "storage.init_db(); "
        "print(json.dumps({"
        "'profile': storage.get_person_profile(909), "
        "'group_profile': storage.get_person_profile(909, for_group=True), "
        "'continuity': storage.get_person_continuity(909), "
        "'revision_count': storage.get_person_memory_revision_count(909), "
        "'revisions': storage.get_person_memory_revisions(909)"
        "}, ensure_ascii=False))"
    )
    recovered = __import__("json").loads(subprocess.check_output(
        [sys.executable, "-c", script], env=env, text=True
    ))

    assert recovered["profile"] == "Обновлённый личный портрет"
    assert recovered["group_profile"] == "Обновлённый общий портрет"
    assert recovered["continuity"] == second
    assert recovered["continuity"]["advice"][-1]["status"] == "tried"
    assert recovered["continuity"]["advice"][-1]["evidence_ids"] == ["reply:202", "db:105"]
    assert recovered["revision_count"] == 2
    assert len(recovered["revisions"]) == 2
    assert recovered["revisions"][-1]["memory"]["continuity"] == second



def test_person_memory_batch_marks_only_rows_included_in_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "memory_batches.db")
    storage.init_db()
    user_id = 919
    storage.ensure_memory_default(user_id, user_id, True, "2026-12-08T00:00:00Z")
    for index in range(105):
        storage.save_message(
            user_id, user_id, "Путник", f"Реплика {index}", index + 1,
            f"2026-12-08T00:{index // 60:02d}:{index % 60:02d}Z",
        )

    batch = storage.get_person_messages(user_id, limit=100, only_unanalysed=True)
    assert len(batch) == 100
    batch_ids = [row["id"] for row in batch]
    assert storage.mark_person_messages_analysed(user_id, batch_ids) == 100
    assert storage.count_person_unanalysed(user_id) == 5

    # An empty batch must never consume the pending backlog.
    assert storage.mark_person_messages_analysed(user_id, []) == 0
    assert storage.count_person_unanalysed(user_id) == 5


def test_npc_meeting_and_promise_consequences_are_idempotent_after_reopen(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "npc_lifecycle.db")
    storage.init_db()
    storage.record_skaz_npc_encounter(
        1, "rem", "Рем", "Малая Скобяная", "Поговорили у лавки", "day-1"
    )
    meeting_event = storage.create_skaz_npc_event(
        "rem", "Рем", 2, "meeting", "Встреча с Ремом",
        "Рем ждёт у переплётной", "day-2", location="переплётная у Нижнего края",
    )
    meeting = storage.create_skaz_npc_meeting(meeting_event["id"], "accepted-at")
    assert meeting and meeting["status"] == "waiting"
    first_outcome = storage.advance_skaz_npc_meetings(
        meeting["scheduled_day"], meeting["location"], "met-at"
    )
    assert len(first_outcome) == 1
    assert first_outcome[0]["status"] == "met"
    assert storage.advance_skaz_npc_meetings(
        meeting["scheduled_day"], meeting["location"], "duplicate-at"
    ) == []
    request_event = storage.create_skaz_npc_event(
        "rem", "Рем", 3, "request", "Свёрток для мастерской",
        "Отнести свёрток, не помяв бумагу", "day-3",
    )
    promise = storage.create_skaz_npc_promise(
        request_event["id"], "Отнести свёрток в мастерскую", "promise-at"
    )
    assert promise and promise["status"] == "open"
    assert storage.resolve_skaz_npc_promise(promise["id"], "kept", "kept-at") is True
    assert storage.resolve_skaz_npc_promise(promise["id"], "broken", "duplicate-outcome-at") is False
    storage.init_db()
    assert storage.advance_skaz_npc_meetings(
        meeting["scheduled_day"], meeting["location"], "after-restart"
    ) == []
    assert storage.resolve_skaz_npc_promise(
        promise["id"], "broken", "after-restart"
    ) is False
    with storage.connect() as connection:
        relationship = connection.execute(
            "SELECT encounters,trust FROM skaz_npc_relationships WHERE npc_id='rem'"
        ).fetchone()
        meeting_row = connection.execute(
            "SELECT status FROM skaz_npc_meetings WHERE id=?", (meeting["id"],)
        ).fetchone()
        promise_row = connection.execute(
            "SELECT status FROM skaz_npc_promises WHERE id=?", (promise["id"],)
        ).fetchone()
        meeting_deeds = connection.execute(
            "SELECT COUNT(*) FROM skaz_npc_deeds WHERE npc_id='rem' AND deed_type='meeting_met'"
        ).fetchone()[0]
        promise_deeds = connection.execute(
            "SELECT COUNT(*) FROM skaz_npc_deeds WHERE npc_id='rem' AND deed_type='kept'"
        ).fetchone()[0]
        ledger_entries = connection.execute(
            "SELECT entries_json FROM skaz_life_ledger WHERE day_index=?",
            (meeting["scheduled_day"],),
        ).fetchone()
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert tuple(relationship) == (1, 3)
    assert meeting_row["status"] == "met"
    assert promise_row["status"] == "kept"
    assert meeting_deeds == 1
    assert promise_deeds == 1
    assert ledger_entries is not None
    entries = __import__("json").loads(ledger_entries["entries_json"])
    assert len(entries) == 2
    assert {item["kind"] for item in entries} == {"npc_meeting_met", "npc_promise_kept"}



def test_telegram_message_receipts_make_replayed_updates_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "telegram_receipts.db")
    storage.init_db()

    assert storage.save_message(-100700, 42, "Путник", "Привет", 9001, "2026-12-08T10:00:00Z") is True
    assert storage.save_message(-100700, 42, "Путник", "Привет", 9001, "2026-12-08T10:00:01Z") is False
    assert storage.save_message(-100701, 42, "Путник", "Привет", 9001, "2026-12-08T10:00:02Z") is True

    with storage.connect() as connection:
        rows = connection.execute(
            "SELECT chat_id,telegram_message_id,message FROM messages ORDER BY id"
        ).fetchall()
    assert [(row["chat_id"], row["telegram_message_id"], row["message"]) for row in rows] == [
        (-100700, 9001, "Привет"),
        (-100701, 9001, "Привет"),
    ]


def test_imported_telegram_message_also_blocks_later_live_replay(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "import_receipt.db")
    storage.init_db()
    imported = [{
        "telegram_message_id": 9010, "user_id": 42, "display_name": "Путник",
        "message": "Старая реплика", "created_at": "2025-01-01T10:00:00Z",
    }]
    assert storage.import_messages(-100702, imported) == 1
    assert storage.save_message(
        -100702, 42, "Путник", "Старая реплика", 9010, "2025-01-01T10:00:00Z"
    ) is False


def test_message_search_uses_optional_fts5_and_preserves_consent_and_delete_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "message_search.db")
    storage.init_db()
    chat_id = -100880
    opted_in = 880
    pre_consent_user = 881
    storage.set_memory_consent(chat_id, opted_in, True, "2026-12-08T09:00:00Z")
    storage.set_memory_consent(chat_id, pre_consent_user, True, "2026-12-08T11:00:00Z")
    storage.save_message(
        chat_id, opted_in, "Путник", "Я видел Сквозника возле старого амулета",
        88001, "2026-12-08T10:00:00Z",
    )
    storage.save_message(
        chat_id, pre_consent_user, "Другой", "Сквозник спрятал амулет",
        88002, "2026-12-08T10:01:00Z",
    )

    found = storage.search_messages(chat_id, "сквозника амулет", limit=8)
    assert [row["telegram_message_id"] for row in found] == [88001]

    # The lexical fallback remains available for Android SQLite builds without FTS5.
    enabled = storage._MESSAGE_FTS5_AVAILABLE
    try:
        storage._MESSAGE_FTS5_AVAILABLE = False
        fallback = storage.search_messages(chat_id, "сквозника амулет", limit=8)
        assert [row["telegram_message_id"] for row in fallback] == [88001]
    finally:
        storage._MESSAGE_FTS5_AVAILABLE = enabled

    if enabled:
        with storage.connect() as connection:
            connection.execute(
                "UPDATE messages SET message=? WHERE telegram_message_id=?",
                ("Я нашёл старую рукопись", 88001),
            )
        assert storage.search_messages(chat_id, "сквозник амулет") == []
        assert [row["telegram_message_id"] for row in storage.search_messages(chat_id, "рукопись")] == [88001]

    # Forgetting a participant removes source rows; the FTS delete trigger must follow.
    assert storage.forget_user_data(chat_id, opted_in) == 1
    assert storage.search_messages(chat_id, "рукопись" if enabled else "сквозник") == []
    with storage.connect() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_pending_memory_work_lists_only_consent_eligible_backlogs(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "pending_memory.db")
    storage.init_db()
    first_chat, second_chat = -100990, -100991
    first_user, second_user = 990, 991
    storage.set_memory_consent(first_chat, first_user, True, "2026-12-08T09:00:00Z")
    storage.set_memory_consent(second_chat, second_user, True, "2026-12-08T11:00:00Z")

    for index in range(5):
        storage.save_message(
            first_chat, first_user, "Путник", f"Обсуждение первой темы {index}",
            99000 + index, f"2026-12-08T10:0{index}:00Z",
        )
        # These records predate the participant's memory start time and must
        # not enter either the group or personal analysis queue.
        storage.save_message(
            second_chat, second_user, "Собеседник", f"Старая тема {index}",
            99100 + index, f"2026-12-08T10:0{index}:00Z",
        )

    assert storage.get_chats_with_pending_analysis(min_count=5) == [first_chat]
    assert storage.get_users_with_pending_person_analysis(min_count=5) == [first_user]

    with storage.connect() as connection:
        connection.execute(
            "UPDATE messages SET analysed=1 WHERE chat_id=?",
            (first_chat,),
        )
        connection.execute(
            "UPDATE messages SET person_analysed=1 WHERE user_id=?",
            (first_user,),
        )
    assert storage.get_chats_with_pending_analysis(min_count=5) == []
    assert storage.get_users_with_pending_person_analysis(min_count=5) == []



def test_current_continuity_survives_restart_and_replay_without_cross_user_leakage(tmp_path, monkeypatch):
    from conversation_memory import (
        empty_continuity,
        format_continuity,
        merge_continuity,
        parse_continuity,
    )

    monkeypatch.setattr(storage, "DB", tmp_path / "continuity_restart_replay.db")
    storage.init_db()
    user_id = 731
    other_user_id = 732

    first = parse_continuity(
        {
            "open_threads": [{
                "text": "Продолжить проверку памяти Сказа после перезапуска",
                "status": "open",
                "source_kind": "direct_user",
                "evidence_ids": ["db:101"],
            }],
            "preferences": [{
                "text": "Предпочитает офлайн-проверки без расхода квоты ИИ",
                "status": "confirmed",
                "source_kind": "direct_user",
                "evidence_ids": ["db:101"],
            }],
        },
        {"db:101"},
    )
    storage.save_person_profile(
        user_id,
        "Синтетический собеседник",
        "Тестовый профиль",
        "2026-12-09T17:00:00+00:00",
        continuity=merge_continuity(empty_continuity(), first),
    )

    # Simulate a process restart: close handles, reinitialize schema, reload state.
    with storage.connect() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    storage.init_db()
    restored = storage.get_person_continuity(user_id)
    assert restored["open_threads"][0]["text"] == (
        "Продолжить проверку памяти Сказа после перезапуска"
    )
    assert "Продолжить проверку памяти Сказа после перезапуска" in format_continuity(
        restored, "А что теперь?"
    )

    # A later uncertain summary must not erase the confirmed preference.
    second = parse_continuity(
        {
            "preferences": [{
                "text": "Предпочитает офлайн-проверки без расхода квоты ИИ",
                "status": "tentative",
                "source_kind": "inference",
                "evidence_ids": ["db:102"],
            }],
            "corrections": [{
                "text": "Явно уточнил: сначала проверяем память без вызовов ИИ",
                "status": "confirmed",
                "source_kind": "explicit_correction",
                "evidence_ids": ["db:103"],
            }],
        },
        {"db:102", "db:103"},
    )
    updated = merge_continuity(restored, second)
    storage.save_person_profile(
        user_id,
        "Синтетический собеседник",
        "Тестовый профиль после продолжения",
        "2026-12-09T17:05:00+00:00",
        continuity=updated,
    )

    # Reload again and verify both continuity and user isolation.
    storage.init_db()
    replayed = storage.get_person_continuity(user_id)
    preference = replayed["preferences"][0]
    assert preference["status"] == "confirmed"
    assert preference["source_kind"] == "direct_user"
    assert replayed["corrections"][0]["source_kind"] == "explicit_correction"
    assert "без вызовов ИИ" in format_continuity(
        replayed, "Я уточнил, что проверяем без вызовов ИИ"
    )
    assert storage.get_person_continuity(other_user_id) == {}

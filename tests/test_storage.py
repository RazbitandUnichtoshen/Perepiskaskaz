import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import storage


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



def test_memory_defaults_are_automatic_but_explicit_opt_out_is_respected(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "memory_defaults.db")
    storage.init_db()
    chat_id, user_id = -100900, 501

    assert storage.ensure_memory_default(chat_id, user_id, True, "2026-12-04T10:00:00Z")
    assert storage.has_memory_consent(chat_id, user_id) is True

    storage.set_memory_consent(chat_id, user_id, False, "2026-12-04T11:00:00Z")
    assert storage.ensure_memory_default(chat_id, user_id, True, "2026-12-04T12:00:00Z") is False
    assert storage.has_memory_consent(chat_id, user_id) is False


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


def test_forget_person_data_removes_cross_chat_history_and_keeps_opt_out(tmp_path, monkeypatch):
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



def test_group_enable_backfills_existing_members_and_respects_opt_out(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "group_backfill.db")
    storage.init_db()
    chat_id = -1001234
    storage.save_message(chat_id, 10, "Аня", "Старая запись Ани", 1, "2026-12-01T10:00:00+00:00")
    storage.save_message(chat_id, 20, "Борис", "Старая запись Бориса", 2, "2026-12-01T11:00:00+00:00")
    storage.set_memory_consent(chat_id, 20, False, "2026-12-02T10:00:00+00:00")

    assert storage.enable_chat_memory_for_existing_members(chat_id, "2026-12-04T10:00:00+00:00") == 2
    assert storage.has_memory_consent(chat_id, 10) is True
    assert storage.has_memory_consent(chat_id, 20) is False
    assert len(storage.get_recent_messages(chat_id, 10)) == 1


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

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from import_telegram_export import parse_export


def test_parse_telegram_desktop_json_and_skip_non_messages():
    data = {
        "name": "Таверна",
        "messages": [
            {"id": 3, "type": "service", "text": "Участник вступил"},
            {"id": 8, "type": "message", "date": "2025-01-02T10:00:00",
             "from": "Китан", "from_id": "user42",
             "text": [{"type": "plain", "text": "Привет "},
                      {"type": "bold", "text": "всем"}]},
            {"id": 9, "type": "message", "from": "Китан", "text": ""},
        ],
    }
    rows = parse_export(data)
    assert len(rows) == 1
    assert rows[0]["telegram_message_id"] == 8
    assert rows[0]["user_id"] == 42
    assert rows[0]["message"] == "Привет всем"


def test_parse_export_skips_obvious_credentials():
    data = {"messages": [
        {"id": 1, "type": "message", "from": "A",
         "text": "ключ sk-or-v1-ABCDEFGHIJKLMNOPQRSTUVWXYZ123456"},
        {"id": 2, "type": "message", "from": "A", "text": "обычное сообщение"},
    ]}
    rows = parse_export(data)
    assert [row["telegram_message_id"] for row in rows] == [2]



def test_missing_export_date_stays_unknown_instead_of_using_import_time():
    rows = parse_export({"messages": [
        {"id": 15, "type": "message", "from": "Путник",
         "from_id": "user15", "text": "Сообщение без даты"},
    ]})
    assert rows[0]["created_at"] == ""


def test_unix_export_timestamp_is_converted_to_iso():
    rows = parse_export({"messages": [
        {"id": 16, "type": "message", "date_unixtime": "1735689600",
         "from": "Путник", "from_id": "user16", "text": "С датой"},
    ]})
    assert rows[0]["created_at"].startswith("2025-01-01T00:00:00")



def test_importer_filters_common_passwords_and_verification_codes():
    data = {"messages": [
        {"id": 3, "type": "message", "from": "A",
         "text": "password: hunter2"},
        {"id": 4, "type": "message", "from": "A",
         "text": "код подтверждения: 123456"},
        {"id": 5, "type": "message", "from": "A",
         "text": "ключ к разгадке находится в таверне"},
    ]}
    rows = parse_export(data)
    assert [row["telegram_message_id"] for row in rows] == [5]



def test_media_only_export_entries_are_preserved_as_markers():
    rows = parse_export({"messages": [
        {"id": 21, "type": "message", "media_type": "voice_message",
         "from": "Путник", "from_id": "user21"},
    ]})
    assert len(rows) == 1
    assert rows[0]["message"] == "[медиа: voice_message]"

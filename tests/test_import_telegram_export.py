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

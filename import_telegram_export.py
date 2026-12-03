"""Import a single-chat Telegram Desktop JSON export into the local SQLite archive.

Run only after the group has agreed to historical import. The export stays local;
this script does not upload it to GitHub or send it to OpenRouter.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from storage import DB, import_messages, init_db, is_enabled


def _text(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts).strip()
    return ""


def _user_id(from_id, sender):
    match = re.search(r"(\d+)$", str(from_id or ""))
    if match:
        return int(match.group(1))
    digest = hashlib.sha256(str(sender or "unknown").encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") & 0x7FFFFFFFFFFFFFFF


def _looks_like_secret(text):
    patterns = (
        r"\bsk-[A-Za-z0-9_-]{20,}",
        r"\bgh[pousr]_[A-Za-z0-9]{20,}",
        r"\b\d{5,12}:[A-Za-z0-9_-]{20,}\b",
        r"\bxox[baprs]-[A-Za-z0-9-]{15,}",
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        r"(?i)\b(?:password|passwd|пароль|api[_ -]?key|access[_ -]?token)\s*[:=]\s*[^\s,;]+",
        r"(?i)\b(?:otp|2fa|код подтверждения|verification code)\s*[:#=]?\s*\d{4,8}\b",
        r"\b(?:\d[ -]*?){13,19}\b",
    )
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def parse_export(data):
    """Parse Telegram Desktop's single-chat result.json format."""
    if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
        raise ValueError("Ожидается JSON-экспорт одного чата Telegram Desktop (result.json).")
    parsed = []
    for item in data["messages"]:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        content = _text(item.get("text"))
        media_type = str(item.get("media_type") or "").strip()
        if media_type:
            safe_kind = re.sub(r"[^a-zA-Zа-яА-ЯёЁ0-9 _-]", "", media_type)[:40]
            content = f"[медиа: {safe_kind}] {content}".strip()
        if not content or _looks_like_secret(content):
            continue
        try:
            message_id = int(item["id"])
        except (KeyError, TypeError, ValueError):
            continue
        sender = str(item.get("from") or item.get("actor") or "Неизвестный участник")
        created = str(item.get("date") or item.get("date_unixtime") or "")
        if created.isdigit():
            created = datetime.fromtimestamp(int(created), timezone.utc).isoformat()
        parsed.append({
            "telegram_message_id": message_id,
            "user_id": _user_id(item.get("from_id"), sender),
            "display_name": sender[:120],
            "message": content,
            "created_at": created,
        })
    parsed.sort(key=lambda row: row["telegram_message_id"])
    return parsed


def main():
    parser = argparse.ArgumentParser(description="Локальный импорт истории Telegram Desktop JSON")
    parser.add_argument("json_file", type=Path, help="result.json из экспорта одного группового чата")
    parser.add_argument("--chat-id", type=int, required=True, help="ID группы в Telegram Bot API (обычно начинается с -100)")
    parser.add_argument("--confirm-consent", action="store_true", help="подтвердить согласие участников на импорт старой истории")
    parser.add_argument("--expected-chat-name", help="дополнительная проверка названия экспортированной группы")
    parser.add_argument("--dry-run", action="store_true", help="только посчитать сообщения, не записывать в SQLite")
    args = parser.parse_args()

    if not args.confirm_consent:
        parser.error("Перед импортом нужно подтвердить согласие участников: --confirm-consent")
    if not args.json_file.is_file():
        parser.error(f"Файл не найден: {args.json_file}")
    data = json.loads(args.json_file.read_text(encoding="utf-8"))
    rows = parse_export(data)
    export_name = str(data.get("name") or "")
    if args.expected_chat_name and export_name.casefold() != args.expected_chat_name.casefold():
        parser.error(
            f"Название экспорта не совпадает: ожидалось {args.expected_chat_name!r}, "
            f"в файле {export_name!r}. База не изменена."
        )
    if args.dry_run:
        authors = len({row["user_id"] for row in rows})
        print(f"Экспорт: {export_name or 'название не указано'}")
        print(f"Готово к импорту: {len(rows)} текстовых сообщений от {authors} отправителей. База не изменена.")
        return
    init_db()
    if not is_enabled(args.chat_id):
        parser.error("Сначала включите летопись в нужной группе командой /enable.")
    count = import_messages(args.chat_id, rows)
    print(f"Экспорт: {export_name or 'название не указано'}")
    print(f"Импорт завершён: добавлено {count} новых сообщений; дубликаты пропущены.")
    print(f"База: {DB}")


if __name__ == "__main__":
    main()

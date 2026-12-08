#!/usr/bin/env python3
"""Create a short-lived, credential-redacted review transcript from one private Skaz archive."""
from __future__ import annotations

import argparse
import gzip
import json
import re
from pathlib import Path

PRIVATE_ARCHIVE_RE = re.compile(r"^conversations/v2/private_[0-9a-f]{64}\.jsonl\.gz$")
SECRET_PATTERNS = (
    (re.compile(r"(?i)-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), "[ЗАКРЫТЫЙ КЛЮЧ СКРЫТ]"),
    (re.compile(r"(?i)bearer\s+\S+"), "Bearer [СКРЫТО]"),
    (re.compile(r"(?i)bot[0-9]{5,}:[A-Za-z0-9_-]+"), "[ТОКЕН TELEGRAM СКРЫТ]"),
    (re.compile(r"(?i)(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"), "[ТОКЕН GITHUB СКРЫТ]"),
    (re.compile(r"(?i)xox[baprs]-[A-Za-z0-9-]{10,}"), "[ТОКЕН SLACK СКРЫТ]"),
    (re.compile(r"(?i)AKIA[0-9A-Z]{16}"), "[КЛЮЧ AWS СКРЫТ]"),
    (re.compile(r"(?i)sk-or-v1-[a-z0-9_-]{12,}|sk-[a-z0-9_-]{20,}"), "[КЛЮЧ API СКРЫТ]"),
    (re.compile(r"(?i)(api[_ -]?key|token|password|пароль|ключ)\s*[:=]\s*[^\s,;\[]+"), r"\1=[СКРЫТО]"),
)


def redact_credentials(value: object) -> str:
    text = str(value or "")
    for pattern, replacement in SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def render_transcript(records: list[dict]) -> str:
    lines = [
        "# Личная переписка Сказа — временная копия для ревизии",
        "",
        f"Записей: {len(records)}",
        "",
        "> Файл содержит личные сообщения. Не пересылай его и не добавляй в публичные материалы.",
        "",
    ]
    for item in records:
        stamp = str(item.get("time") or "").strip()
        speaker = str(item.get("role") or "Собеседник").strip() or "Собеседник"
        body = redact_credentials(item.get("text", "")).strip()
        if not body:
            continue
        lines.extend([f"## {speaker}" + (f" · {stamp}" if stamp else ""), "", body, ""])
    return "\n".join(lines).rstrip() + "\n"


def load_archive(path: Path) -> list[dict]:
    if (
        not re.fullmatch(r"private_[0-9a-f]{64}\\.jsonl\\.gz", path.name)
        or path.parent.name != "v2"
        or path.parent.parent.name != "conversations"
    ):
        raise ValueError("Разрешён только архив личного чата в conversations/v2.")
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        records = []
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"Некорректная JSONL-запись в строке {number}") from error
            if not isinstance(item, dict):
                raise ValueError(f"Запись {number} должна быть JSON-объектом")
            records.append(item)
    return records


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    records = load_archive(args.archive)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_transcript(records), encoding="utf-8")
    print(f"Conversation review export ready: {len(records)} records")


if __name__ == "__main__":
    main()

import gzip
import json

import pytest

from tools.export_private_conversation import load_archive, redact_credentials, render_transcript


def test_private_archive_is_rendered_as_readable_transcript(tmp_path):
    archive = tmp_path / "conversations" / "v2" / ("private_" + "a" * 64 + ".jsonl.gz")
    archive.parent.mkdir(parents=True)
    with gzip.open(archive, "wt", encoding="utf-8") as handle:
        handle.write(json.dumps({"time": "2026-12-08T10:00:00Z", "role": "Путник", "text": "Привет"}) + "\n")
        handle.write(json.dumps({"time": "2026-12-08T10:00:01Z", "role": "Сказ", "text": "Здравствуй"}) + "\n")
    records = load_archive(archive)
    transcript = render_transcript(records)
    assert "Путник" in transcript and "Сказ" in transcript
    assert "Привет" in transcript and "Здравствуй" in transcript


def test_review_export_redacts_provider_tokens():
    secret = "sk-or-v1-" + "a" * 30
    redacted = redact_credentials("ключ " + secret)
    assert secret not in redacted
    assert "[КЛЮЧ API СКРЫТ]" in redacted


def test_group_archive_is_rejected(tmp_path):
    archive = tmp_path / "conversations" / "v2" / ("group_" + "b" * 64 + ".jsonl.gz")
    archive.parent.mkdir(parents=True)
    with gzip.open(archive, "wt", encoding="utf-8") as handle:
        handle.write("{}\\n")
    with pytest.raises(ValueError):
        load_archive(archive)



def test_private_review_can_read_sanitized_technical_diagnostics(tmp_path):
    archive = tmp_path / "diagnostics" / "android" / "latest.jsonl.gz"
    archive.parent.mkdir(parents=True)
    with gzip.open(archive, "wt", encoding="utf-8") as handle:
        handle.write(json.dumps({"event": "telegram_connected", "stage": "startup"}) + "\\n")
    from tools.export_private_conversation import load_diagnostics, render_diagnostics
    rows = load_diagnostics(archive)
    assert rows[0]["event"] == "telegram_connected"
    assert '"stage":"startup"' in render_diagnostics(rows)

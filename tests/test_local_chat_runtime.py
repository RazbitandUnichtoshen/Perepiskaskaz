import logging

import local_chat_runtime


class FakeBot:
    def __init__(self, health=None):
        self.calls = []
        self.health = health or {
            "readable": True, "quick_check": ["ok"],
            "integrity_check": ["ok"], "size_bytes": 123,
        }

    def init_db(self):
        self.calls.append("init_db")

    def record_sqlite_health(self):
        self.calls.append("record_sqlite_health")
        return self.health

    def write_runtime_status(self, message):
        self.calls.append(("write_runtime_status", message))


def test_shared_local_chat_bootstrap_runs_creative_sqlite_and_status(monkeypatch, tmp_path):
    docs = [("one.md", "# Сказ")]
    monkeypatch.setattr(local_chat_runtime, "log", logging.getLogger("test.local_chat_runtime"))
    import creative_context
    monkeypatch.setattr(creative_context, "refresh_creative_docs", lambda: docs)
    bot = FakeBot()
    result = local_chat_runtime.initialize_local_chat_runtime(
        bot, tmp_path, ready_message="Готов.",
    )
    assert result["creative_documents"] == 1
    assert result["database_healthy"] is True
    assert bot.calls == [
        "init_db", "record_sqlite_health", ("write_runtime_status", "Готов."),
    ]


def test_shared_local_chat_bootstrap_fails_closed_when_creative_is_missing(monkeypatch, tmp_path):
    import creative_context
    monkeypatch.setattr(creative_context, "refresh_creative_docs", lambda: [])
    bot = FakeBot()
    try:
        local_chat_runtime.initialize_local_chat_runtime(
            bot, tmp_path, ready_message="Готов.",
        )
    except RuntimeError as error:
        assert "творческую мастерскую" in str(error)
    else:
        raise AssertionError("local chat must not start without its creative library")
    assert bot.calls == []


def test_shared_local_chat_bootstrap_reports_unhealthy_database_without_hiding_status(monkeypatch, tmp_path, caplog):
    import creative_context
    monkeypatch.setattr(creative_context, "refresh_creative_docs", lambda: [("one.md", "# Сказ")])
    bot = FakeBot({
        "readable": True, "quick_check": ["ok"],
        "integrity_check": ["corrupt"], "size_bytes": 123,
    })
    with caplog.at_level(logging.ERROR, logger="chronicle.local_chat_runtime"):
        result = local_chat_runtime.initialize_local_chat_runtime(
            bot, tmp_path, ready_message="Чат запущен с предупреждением.",
        )
    assert result["database_healthy"] is False
    assert "health check did not pass" in caplog.text
    assert bot.calls[-1] == ("write_runtime_status", "Чат запущен с предупреждением.")

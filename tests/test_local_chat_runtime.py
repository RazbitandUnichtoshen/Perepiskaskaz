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


def configure_creative_root(monkeypatch, tmp_path):
    import creative_context

    root = tmp_path / "creative"
    monkeypatch.setenv("SKAZ_CREATIVE_DIR", str(root))
    monkeypatch.setattr(creative_context, "CREATIVE_DIR", root)
    return creative_context, root


def test_shared_local_chat_bootstrap_runs_creative_sqlite_and_status(monkeypatch, tmp_path):
    creative_context, root = configure_creative_root(monkeypatch, tmp_path)
    docs = [("one.md", "# Сказ")]
    captured = []
    monkeypatch.setattr(local_chat_runtime, "log", logging.getLogger("test.local_chat_runtime"))
    monkeypatch.setattr(
        creative_context, "refresh_creative_docs",
        lambda directory=None: captured.append(directory) or docs,
    )
    bot = FakeBot()
    result = local_chat_runtime.initialize_local_chat_runtime(
        bot, tmp_path, ready_message="Готов.",
    )
    assert captured == [root.resolve()]
    assert result["creative_documents"] == 1
    assert result["database_healthy"] is True
    assert bot.calls == [
        "init_db", "record_sqlite_health", ("write_runtime_status", "Готов."),
    ]


def test_shared_local_chat_bootstrap_fails_closed_when_creative_is_missing(monkeypatch, tmp_path):
    creative_context, root = configure_creative_root(monkeypatch, tmp_path)
    monkeypatch.setattr(creative_context, "refresh_creative_docs", lambda directory=None: [])
    bot = FakeBot()
    try:
        local_chat_runtime.initialize_local_chat_runtime(
            bot, tmp_path, ready_message="Готов.",
        )
    except RuntimeError as error:
        assert "творческую мастерскую" in str(error)
        assert str(root.resolve()) in str(error)
    else:
        raise AssertionError("local chat must not start without its creative library")
    assert bot.calls == []


def test_shared_local_chat_bootstrap_rejects_environment_changed_after_core_import(monkeypatch, tmp_path):
    import creative_context

    configured = tmp_path / "creative-at-import"
    changed = tmp_path / "creative-after-import"
    monkeypatch.setattr(creative_context, "CREATIVE_DIR", configured)
    monkeypatch.setenv("SKAZ_CREATIVE_DIR", str(changed))
    bot = FakeBot()

    try:
        local_chat_runtime.initialize_local_chat_runtime(
            bot, tmp_path, ready_message="Готов.",
        )
    except RuntimeError as error:
        assert "до импорта bot" in str(error)
        assert str(configured.resolve()) in str(error)
        assert str(changed.resolve()) in str(error)
    else:
        raise AssertionError("a stale creative retrieval root must fail closed")
    assert bot.calls == []


def test_shared_local_chat_bootstrap_reports_unhealthy_database_without_hiding_status(monkeypatch, tmp_path, caplog):
    creative_context, _root = configure_creative_root(monkeypatch, tmp_path)
    monkeypatch.setattr(
        creative_context, "refresh_creative_docs",
        lambda directory=None: [("one.md", "# Сказ")],
    )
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

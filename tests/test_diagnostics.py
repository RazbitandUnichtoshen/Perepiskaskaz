import asyncio
import base64
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import diagnostics


class DiagnosticLogTests(unittest.TestCase):
    def test_remote_report_extension_matches_compressed_payload(self):
        self.assertEqual(diagnostics.REMOTE_PATH, "diagnostics/android/latest.jsonl.gz")

    def test_record_writes_only_allowlisted_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            target = directory / "diagnostics.jsonl"
            with patch.object(diagnostics, "DATA_DIR", directory), patch.object(diagnostics, "DIAGNOSTICS_FILE", target):
                diagnostics.record_diagnostic(
                    "openrouter_http_error",
                    model="provider/model:free",
                    http_status=401,
                    provider_message="invalid key",
                    backend="ollama:qwen2.5:3b",
                    timeout_seconds=120,
                    retryable=True,
                    disabled_until_restart=False,
                    prompt="private conversation must never be logged",
                )
            item = json.loads(target.read_text(encoding="utf-8").strip())
            self.assertEqual(item["event"], "openrouter_http_error")
            self.assertEqual(item["http_status"], 401)
            self.assertEqual(item["backend"], "ollama:qwen2.5:3b")
            self.assertEqual(item["timeout_seconds"], 120)
            self.assertIs(item["retryable"], True)
            self.assertIs(item["disabled_until_restart"], False)
            self.assertNotIn("prompt", item)
            self.assertNotIn("private conversation", target.read_text(encoding="utf-8"))

    def test_owner_panel_metadata_is_allowlisted_without_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            target = directory / "diagnostics.jsonl"
            with patch.object(diagnostics, "DATA_DIR", directory), patch.object(diagnostics, "DIAGNOSTICS_FILE", target):
                diagnostics.record_diagnostic(
                    "owner_panel_request_finished",
                    component="python_panel",
                    operation="draft",
                    status="failed",
                    request_type="draft",
                    action_type="message",
                    recipients_count=4,
                    elapsed_ms=1200,
                    error_type="TimeoutError",
                    intention="private owner instruction must never be logged",
                )
            item = json.loads(target.read_text(encoding="utf-8").strip())
            assert item["component"] == "python_panel"
            assert item["operation"] == "draft"
            assert item["status"] == "failed"
            assert item["request_type"] == "draft"
            assert item["recipients_count"] == 4
            assert item["elapsed_ms"] == 1200
            assert "intention" not in item
            assert "private owner instruction" not in target.read_text(encoding="utf-8")

    def test_secret_values_are_redacted(self):
        secrets = [
            "Bearer abcdefghijklmnop",
            "bot123456:ABC_def-123",
            "sk-or-v1-123456789012345678",
            "ghp_" + "A" * 36,
            "github_pat_" + "B" * 32,
            "xoxb-" + "1234567890-abcdefghijklmnop",
            "AKIA" + "A" * 16,
            "https://example.test/?access_token=very-secret-value",
            "api_key=another-secret-value",
            "-----BEGIN PRIVATE KEY-----\\nprivate-material\\n-----END PRIVATE KEY-----",
        ]
        value = diagnostics._safe(" | ".join(secrets), limit=2000)
        for secret in secrets:
            self.assertNotIn(secret, value)
        for marker in ("[REDACTED",):
            self.assertIn(marker, value)


    def test_conversation_snapshot_preserves_dialogue_but_redacts_credentials(self):
        snapshot = diagnostics.build_conversation_snapshot([
            {"role": "user", "time": "2026-12-04T10:00:00Z",
             "text": "Привет! мой ключ api_key=sk-or-v1-123456789012345678"},
            {"role": "assistant", "time": "2026-12-04T10:00:02Z",
             "text": "Здравствуй. Bearer abcdefghijklmnop"},
        ])
        self.assertIn("Привет!", snapshot)
        self.assertIn("Здравствуй.", snapshot)
        self.assertIn("[КЛЮЧ API СКРЫТ]", snapshot)
        self.assertNotIn("sk-or-v1-123456789012345678", snapshot)
        self.assertNotIn("abcdefghijklmnop", snapshot)

    def test_conversation_snapshot_redacts_common_provider_tokens(self):
        secrets = [
            "ghp_" + "A" * 36,
            "github_pat_" + "B" * 32,
            "xoxb-" + "1234567890-abcdefghijklmnop",
            "AKIA" + "A" * 16,
        ]
        snapshot = diagnostics.build_conversation_snapshot([
            {"role": "user", "text": " ".join(secrets)}
        ])
        for secret in secrets:
            self.assertNotIn(secret, snapshot)
        self.assertIn("[ТОКЕН GITHUB СКРЫТ]", snapshot)
        self.assertIn("[ТОКЕН SLACK СКРЫТ]", snapshot)
        self.assertIn("[КЛЮЧ AWS СКРЫТ]", snapshot)
        private_key = "-----BEGIN PRIVATE KEY-----\\nsecret-material\\n-----END PRIVATE KEY-----"
        protected = diagnostics.build_conversation_snapshot([{"role": "user", "text": private_key}])
        self.assertNotIn("secret-material", protected)
        self.assertIn("[ЗАКРЫТЫЙ КЛЮЧ СКРЫТ]", protected)

    def test_conversation_snapshot_is_bounded(self):
        rows = [{"role": "user", "time": str(i), "text": f"строка {i}"} for i in range(500)]
        snapshot = diagnostics.build_conversation_snapshot(rows, max_records=20)
        self.assertNotIn('"text":"строка 0"', snapshot)
        self.assertIn('"text":"строка 499"', snapshot)


    def test_conversation_snapshot_keeps_source_ids_for_memory_audit(self):
        snapshot = diagnostics.build_conversation_snapshot([
            {"role": "user", "speaker": "Путник", "time": "2026-12-08T10:00:00Z",
             "source_id": "db:321", "text": "Вернёмся к настройке памяти позже."},
            {"role": "assistant", "time": "2026-12-08T10:04:00Z",
             "source_id": "reply:88", "text": "Я обещаю вернуться к этому вопросу."},
            {"role": "memory", "speaker": "СТРУКТУРИРОВАННАЯ ПАМЯТЬ",
             "time": "2026-12-08T10:05:00Z",
             "text": json.dumps({"open_threads": [{"text": "Настройка памяти", "evidence_ids": ["db:321", "reply:88"]}]})},
        ])
        self.assertIn('"source_id":"db:321"', snapshot)
        self.assertIn('"source_id":"reply:88"', snapshot)
        self.assertIn("db:321", snapshot)
        self.assertIn("reply:88", snapshot)



def test_conversation_archive_paths_are_versioned_and_do_not_expose_raw_chat_ids():
    private_path = diagnostics.conversation_archive_path(270083159)
    group_path = diagnostics.conversation_archive_path(-1001234567890)
    assert private_path.startswith("conversations/v2/private_")
    assert group_path.startswith("conversations/v2/group_")
    assert "270083159" not in private_path
    assert "1001234567890" not in group_path
    assert private_path.endswith(".jsonl.gz")
    assert diagnostics.conversation_archive_path(270083159) == private_path



def test_chat_archive_upload_is_a_fail_closed_compatibility_stub():
    records = [
        {"role": "user", "speaker": "Путник", "time": "2026-12-08T10:00:00Z", "text": "Привет"},
    ]
    with patch.object(
        diagnostics.aiohttp,
        "ClientSession",
        side_effect=AssertionError("conversation export must never access GitHub"),
    ), patch.object(diagnostics, "record_diagnostic") as record:
        result = asyncio.run(diagnostics.upload_chat_conversation("token", 270083159, records))

    assert result is False
    record.assert_called_once_with("conversation_upload_skipped", stage="disabled")

class SQLiteHealthInspectionTests(unittest.TestCase):
    def test_missing_database_is_reported_without_creating_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "missing.db"
            result = diagnostics.inspect_sqlite_database(target)
            self.assertFalse(result["exists"])
            self.assertFalse(target.exists())
            self.assertIsNone(result["quick_check"])
            self.assertIsNone(result["integrity_check"])

    def test_valid_database_reports_both_read_only_checks_and_sidecars(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "healthy.db"
            import sqlite3
            writer = sqlite3.connect(target)
            writer.execute("PRAGMA journal_mode=WAL")
            writer.execute("CREATE TABLE sample(value TEXT)")
            writer.execute("INSERT INTO sample VALUES ('kept')")
            writer.commit()
            result = diagnostics.inspect_sqlite_database(target)
            self.assertTrue(result["exists"])
            self.assertTrue(result["readable"])
            self.assertEqual(result["quick_check"], ["ok"])
            self.assertEqual(result["integrity_check"], ["ok"])
            self.assertTrue(result["wal_present"])
            self.assertTrue(result["shm_present"])
            self.assertEqual(writer.execute("SELECT value FROM sample").fetchone()[0], "kept")
            writer.close()
            self.assertTrue(target.exists())

    def test_corrupt_database_is_reported_without_repair_or_deletion(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "damaged.db"
            target.write_bytes(b"not a sqlite database")
            before = target.read_bytes()
            result = diagnostics.inspect_sqlite_database(target)
            self.assertTrue(result["exists"])
            self.assertFalse(result["readable"])
            self.assertIsNotNone(result["error_type"])
            self.assertEqual(target.read_bytes(), before)


class SQLiteStartupDiagnosticTests(unittest.TestCase):
    def test_record_sqlite_health_logs_only_operational_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            database = directory / "group_chronicle.db"
            import sqlite3
            with sqlite3.connect(database) as connection:
                connection.execute("CREATE TABLE sample(value TEXT)")
                connection.execute("INSERT INTO sample VALUES ('private transcript text')")
            log_path = directory / "diagnostics.jsonl"
            with patch.object(diagnostics, "DATA_DIR", directory), patch.object(diagnostics, "DIAGNOSTICS_FILE", log_path):
                snapshot = diagnostics.record_sqlite_health(database)
            self.assertTrue(snapshot["readable"])
            item = json.loads(log_path.read_text(encoding="utf-8").strip())
            self.assertEqual(item["event"], "sqlite_startup_health")
            self.assertEqual(item["stage"], "after_init_db")
            self.assertEqual(item["sqlite_quick_check"], "ok")
            self.assertEqual(item["sqlite_integrity_check"], "ok")
            self.assertTrue(item["database_exists"])
            self.assertNotIn("private transcript text", log_path.read_text(encoding="utf-8"))
            self.assertNotIn(str(database), log_path.read_text(encoding="utf-8"))

    def test_android_runtime_paths_bind_storage_to_app_private_data_directory(self):
        import importlib
        import os
        import android_entry
        import storage
        previous = os.environ.get("SKAZ_DATA_DIR")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                data = root / "files" / "skaz"
                lore = root / "assets" / "lore"
                lore.mkdir(parents=True)
                configured_data, configured_lore = android_entry.configure_runtime_paths(data, lore)
                self.assertEqual(configured_data, data.resolve())
                self.assertEqual(configured_lore, lore.resolve())
                self.assertEqual(os.environ["SKAZ_DATA_DIR"], str(data.resolve()))
                importlib.reload(storage)
                self.assertEqual(storage.DB, data.resolve() / "group_chronicle.db")
        finally:
            if previous is None:
                os.environ.pop("SKAZ_DATA_DIR", None)
            else:
                os.environ["SKAZ_DATA_DIR"] = previous
            importlib.reload(storage)


def test_record_diagnostic_keeps_allowlisted_dialogue_classifier_metadata():
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        target = directory / "diagnostics.jsonl"
        with patch.object(diagnostics, "DATA_DIR", directory), patch.object(diagnostics, "DIAGNOSTICS_FILE", target):
            diagnostics.record_diagnostic(
                "dialogue_core_reply",
                intent="greeting",
                act="social",
                strategy="offline",
                confidence=0.94,
                message="private dialogue must not be stored",
            )
        item = json.loads(target.read_text(encoding="utf-8").strip())
        assert item["intent"] == "greeting"
        assert item["act"] == "social"
        assert item["strategy"] == "offline"
        assert item["confidence"] == 0.94
        assert "message" not in item
        assert "private dialogue" not in target.read_text(encoding="utf-8")


class AndroidPanelDiagnosticUploadTests(unittest.TestCase):
    def test_android_panel_log_is_merged_into_private_runtime_report(self):
        class FakeResponse:
            def __init__(self, status, payload=None):
                self.status = status
                self.payload = payload or {}

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, traceback):
                return False

            async def json(self, content_type=None):
                return self.payload

        class FakeSession:
            payload = None

            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, traceback):
                return False

            def get(self, url, **kwargs):
                if url.endswith("/repos/" + diagnostics.REPOSITORY):
                    return FakeResponse(200, {"private": True})
                return FakeResponse(404)

            def put(self, url, **kwargs):
                type(self).payload = kwargs.get("json")
                return FakeResponse(201)

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            panel_dir = directory / "owner_panel"
            panel_dir.mkdir()
            (panel_dir / "android-diagnostics.jsonl").write_text(
                json.dumps({
                    "timestamp": "2026-12-08T20:00:00.000Z",
                    "event": "owner_panel_android_state_read_failed",
                    "component": "android_panel",
                    "operation": "read_state",
                    "status": "error",
                    "error_type": "JSONException",
                }) + "\n",
                encoding="utf-8",
            )
            core_log = directory / "diagnostics.jsonl"
            core_log.write_text(json.dumps({
                "timestamp": "2026-12-08T19:59:00Z",
                "event": "telegram_connected",
            }) + "\n", encoding="utf-8")
            with (
                patch.object(diagnostics, "DATA_DIR", directory),
                patch.object(diagnostics, "DIAGNOSTICS_FILE", core_log),
                patch.object(diagnostics.aiohttp, "ClientSession", FakeSession),
            ):
                result = asyncio.run(diagnostics.upload_diagnostics("test-token"))

        assert result is True
        compressed = base64.b64decode(FakeSession.payload["content"])
        report = gzip.decompress(compressed).decode("utf-8")
        assert "owner_panel_android_state_read_failed" in report
        assert "telegram_connected" in report

    def test_android_panel_diagnostic_upload_refuses_public_repository(self):
        class FakeResponse:
            def __init__(self, status, payload=None):
                self.status = status
                self.payload = payload or {}

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, traceback):
                return False

            async def json(self, content_type=None):
                return self.payload

        class FakeSession:
            put_called = False

            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, traceback):
                return False

            def get(self, url, **kwargs):
                return FakeResponse(200, {"private": False})

            def put(self, url, **kwargs):
                type(self).put_called = True
                return FakeResponse(201)

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            core_log = directory / "diagnostics.jsonl"
            core_log.write_text(json.dumps({
                "timestamp": "2026-12-09T10:00:00Z",
                "event": "runtime_started",
            }) + "\n", encoding="utf-8")
            with (
                patch.object(diagnostics, "DATA_DIR", directory),
                patch.object(diagnostics, "DIAGNOSTICS_FILE", core_log),
                patch.object(diagnostics.aiohttp, "ClientSession", FakeSession),
                patch.object(diagnostics, "record_diagnostic"),
            ):
                result = asyncio.run(diagnostics.upload_diagnostics("test-token"))

        assert result is False
        assert FakeSession.put_called is False

class AggregateHealthSnapshotTests(unittest.TestCase):
    def test_snapshot_combines_database_runtime_and_metadata_without_reading_status_contents(self):
        import sqlite3
        from ai_runtime_state import AIRuntimeState
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            database = root / "group_chronicle.db"
            with sqlite3.connect(database) as connection:
                connection.execute("CREATE TABLE sample(value TEXT)")
                connection.execute("INSERT INTO sample VALUES ('must not appear in health output')")
            runtime_status = root / "runtime.status"
            runtime_status.write_text("Bearer do-not-read-this-secret", encoding="utf-8")
            panel_state = root / "owner_panel" / "state.json"
            panel_state.parent.mkdir()
            panel_state.write_text('{"draft_text":"private owner draft must not appear"}', encoding="utf-8")
            log_path = root / "diagnostics.jsonl"
            log_path.write_text(
                json.dumps({"timestamp":"2026-12-09T12:00:00Z","event":"runtime_started","message":"not allowlisted"}) + "\n"
                + json.dumps({"timestamp":"2026-12-09T12:01:00Z","event":"provider_timeout"}) + "\n",
                encoding="utf-8",
            )
            state = AIRuntimeState()
            assert state.local_model_lock.acquire(blocking=False)
            try:
                snapshot = diagnostics.build_health_snapshot(
                    runtime_state=state,
                    db_path=database,
                    status_paths={"runtime": runtime_status, "owner_panel": panel_state},
                    diagnostics_path=log_path,
                )
            finally:
                state.local_model_lock.release()

        rendered = json.dumps(snapshot, ensure_ascii=False)
        assert snapshot["database"]["readable"] is True
        assert snapshot["database"]["quick_check_ok"] is True
        assert snapshot["database"]["integrity_check_ok"] is True
        assert snapshot["runtime"]["local_model_lock_locked"] is True
        assert snapshot["runtime"]["request_lock_locked"] is False
        assert snapshot["diagnostics"]["event_count"] == 2
        assert snapshot["diagnostics"]["latest_event"] == "provider_timeout"
        assert snapshot["status_files"]["owner_panel"]["exists"] is True
        assert "must not appear" not in rendered
        assert "do-not-read-this-secret" not in rendered
        assert "private owner draft" not in rendered
        assert str(root) not in rendered

    def test_snapshot_reports_missing_and_corrupt_files_without_mutating_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = root / "missing.db"
            corrupt = root / "corrupt.db"
            corrupt.write_bytes(b"not sqlite")
            before = corrupt.read_bytes()
            snapshot = diagnostics.build_health_snapshot(
                db_path=missing,
                status_paths={"runtime": ""},
                diagnostics_path=root / "missing.jsonl",
            )
            assert snapshot["database"]["exists"] is False
            assert snapshot["status_files"]["runtime"]["configured"] is False
            assert snapshot["diagnostics"]["exists"] is False
            empty_status_map = diagnostics.build_health_snapshot(db_path=missing, status_paths={}, diagnostics_path=root / "missing.jsonl")
            assert empty_status_map["status_files"] == {}
            damaged = diagnostics.build_health_snapshot(db_path=corrupt, status_paths={}, diagnostics_path=root / "missing.jsonl")
            assert damaged["database"]["exists"] is True
            assert damaged["database"]["readable"] is False
            assert corrupt.read_bytes() == before


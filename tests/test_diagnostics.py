import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import diagnostics


class DiagnosticLogTests(unittest.TestCase):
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
                    prompt="private conversation must never be logged",
                )
            item = json.loads(target.read_text(encoding="utf-8").strip())
            self.assertEqual(item["event"], "openrouter_http_error")
            self.assertEqual(item["http_status"], 401)
            self.assertNotIn("prompt", item)
            self.assertNotIn("private conversation", target.read_text(encoding="utf-8"))

    def test_secret_values_are_redacted(self):
        value = diagnostics._safe("Bearer abcdefghijklmnop bot123456:ABC_def-123 sk-or-v1-123456789012345678")
        self.assertNotIn("abcdefghijklmnop", value)
        self.assertNotIn("ABC_def-123", value)
        self.assertNotIn("sk-or-v1-123456789012345678", value)


if __name__ == "__main__":
    unittest.main()

import unittest
from datetime import datetime, timezone

from openrouter_policy import FreeModelQuota, is_daily_free_limit, is_free_model, next_utc_midnight


class OpenRouterPolicyTests(unittest.TestCase):
    def test_free_routes(self):
        self.assertTrue(is_free_model("openrouter/free"))
        self.assertTrue(is_free_model("nvidia/example:free"))
        self.assertFalse(is_free_model("openai/gpt-4.1"))

    def test_daily_quota_detection_is_specific(self):
        payload = {"error": {"code": 429, "message": "Rate limit exceeded: free-models-per-day. Add 10 credits to unlock 1000 free model requests per day"}}
        self.assertTrue(is_daily_free_limit(payload))
        self.assertFalse(is_daily_free_limit({"error": {"code": 429, "message": "Too many requests; retry after 2 seconds"}}))

    def test_daily_quota_cooldown_expires_at_utc_midnight(self):
        now = datetime(2026, 12, 4, 13, 30, tzinfo=timezone.utc)
        gate = FreeModelQuota()
        reset = gate.block_until_reset(now)
        self.assertEqual(reset, datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc))
        self.assertTrue(gate.is_blocked(now))
        self.assertFalse(gate.is_blocked(reset))
        self.assertIsNone(gate.reset_at_iso())

    def test_naive_timestamp_is_treated_as_utc(self):
        now = datetime(2026, 12, 4, 23, 30)
        self.assertEqual(next_utc_midnight(now), datetime(2026, 12, 5, 0, 0, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()

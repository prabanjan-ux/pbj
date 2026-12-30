import tempfile
import unittest
from pathlib import Path

from ai.model_provider import QuotaExceeded
from ai.quota_manager import QuotaManager


class QuotaManagerTests(unittest.TestCase):
    def test_configured_daily_limit_prevents_another_reservation(self):
        manager = QuotaManager(
            ":memory:",
            {
                ("groq", "model-a"): {
                    "requests_per_day": 1,
                    "daily_reset_timezone": "UTC",
                    "daily_reset_hour": 0,
                }
            },
        )
        self.addCleanup(manager.close)

        reservation = manager.reserve("groq", "model-a", 5, 2)
        manager.finish(
            reservation,
            "groq",
            "model-a",
            prompt_tokens=4,
            completion_tokens=1,
        )

        with self.assertRaises(QuotaExceeded):
            manager.reserve("groq", "model-a", 1, 1)

        other_model = manager.reserve("groq", "model-b", 1, 1)
        self.assertGreater(other_model, 0)

    def test_usage_counts_are_persisted_across_restarts(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "usage.sqlite3"
            first = QuotaManager(
                database,
                {("gemini", "model"): {}},
            )
            reservation = first.reserve("gemini", "model", 12, 4)
            first.finish(
                reservation,
                "gemini",
                "model",
                prompt_tokens=10,
                completion_tokens=3,
            )
            first.close()

            second = QuotaManager(
                database,
                {("gemini", "model"): {}},
            )
            try:
                usage = second.usage()[0]
            finally:
                second.close()

        self.assertEqual(usage["requests_per_day_used"], 1)
        self.assertEqual(usage["tokens_per_day_used"], 13)

    def test_rate_limit_headers_update_remaining_quota(self):
        manager = QuotaManager(":memory:", {("groq", "model"): {}})
        self.addCleanup(manager.close)
        reservation = manager.reserve("groq", "model", 1, 1)

        manager.finish(
            reservation,
            "groq",
            "model",
            headers={
                "x-ratelimit-limit-requests": "100",
                "x-ratelimit-remaining-requests": "0",
                "x-ratelimit-reset-requests": "2m",
                "x-ratelimit-limit-tokens": "5000",
                "x-ratelimit-remaining-tokens": "4000",
                "x-ratelimit-reset-tokens": "5s",
            },
        )

        with self.assertRaises(QuotaExceeded):
            manager.reserve("groq", "model", 1, 1)
        usage = manager.usage()[0]
        self.assertEqual(usage["requests_per_day_limit"], 100)
        self.assertEqual(usage["requests_per_day_remaining"], 0)
        self.assertEqual(usage["tokens_per_minute_remaining"], 4000)

    def test_reservations_decrement_server_reported_remaining_limits(self):
        manager = QuotaManager(":memory:", {("groq", "model"): {}})
        self.addCleanup(manager.close)
        first = manager.reserve("groq", "model", 1, 1)
        manager.finish(
            first,
            "groq",
            "model",
            headers={
                "x-ratelimit-remaining-requests": "2",
                "x-ratelimit-reset-requests": "1h",
                "x-ratelimit-remaining-tokens": "10",
                "x-ratelimit-reset-tokens": "1m",
            },
        )

        manager.reserve("groq", "model", 2, 2)
        usage = manager.usage()[0]

        self.assertEqual(usage["requests_per_day_remaining"], 1)
        self.assertEqual(usage["tokens_per_minute_remaining"], 6)

    def test_retry_after_places_provider_in_cooldown(self):
        manager = QuotaManager(":memory:", {("gemini", "model"): {}})
        self.addCleanup(manager.close)
        reservation = manager.reserve("gemini", "model", 1, 1)
        manager.finish(
            reservation,
            "gemini",
            "model",
            retry_after="30",
        )

        with self.assertRaisesRegex(QuotaExceeded, "cooling down"):
            manager.reserve("gemini", "model", 1, 1)
        self.assertGreater(manager.usage()[0]["cooldown_seconds"], 0)

    def test_duration_parser_accepts_provider_reset_values(self):
        self.assertEqual(QuotaManager.parse_duration("2m59.5s"), 179.5)
        self.assertEqual(QuotaManager.parse_duration("invalid"), None)


if __name__ == "__main__":
    unittest.main()

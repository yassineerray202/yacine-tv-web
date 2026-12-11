import os
import unittest
from unittest.mock import patch

from providers import _safe_http_url, ostora_live_entries


class ProviderAdapterTests(unittest.TestCase):
    def test_ostora_requires_new_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            entries, status = ostora_live_entries()
        self.assertEqual(entries, [])
        self.assertEqual(status["status"], "needs_configuration")
        self.assertIn("OSTORA_XTREAM_BASE_URL", status["message"])

    def test_ostora_does_not_use_a_stale_catalogue_without_account_config(self):
        with patch.dict(os.environ, {
            "OSTORA_XTREAM_BASE_URL": "",
            "OSTORA_XTREAM_USERNAME": "",
            "OSTORA_XTREAM_PASSWORD": "",
        }, clear=False):
            entries, status = ostora_live_entries()
        self.assertEqual(entries, [])
        self.assertNotEqual(status["status"], "ok")

    def test_only_http_urls_are_accepted(self):
        self.assertEqual(_safe_http_url("https://media.example/live.m3u8"), "https://media.example/live.m3u8")
        self.assertEqual(_safe_http_url("javascript:alert(1)"), "")
        self.assertEqual(_safe_http_url("not a url"), "")


if __name__ == "__main__":
    unittest.main()

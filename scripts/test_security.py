#!/usr/bin/env python3
"""Security regression tests for the playback bridge."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import main


class SecurityTests(unittest.TestCase):
    def test_loopback_ipv4_rejected(self):
        with self.assertRaises(Exception):
            main.validate_public_url("https://127.0.0.1/secret")

    def test_private_ipv4_rejected(self):
        with self.assertRaises(Exception):
            main.validate_public_url("https://192.168.1.1/secret")

    def test_http_media_rejected(self):
        with self.assertRaises(Exception):
            main.validate_public_url("http://example.com/live.m3u8")

    def test_authorization_and_cookie_headers_are_not_forwarded(self):
        cleaned = main.clean_headers({
            "Authorization": "Bearer secret",
            "Cookie": "session=secret",
            "User-Agent": "Player",
            "Referer": "https://example.com/"
        })
        self.assertNotIn("Authorization", cleaned)
        self.assertNotIn("Cookie", cleaned)
        self.assertIn("User-Agent", cleaned)
        self.assertIn("Referer", cleaned)

    def test_ostora_credentials_are_not_in_static_generator(self):
        source = (ROOT / "scripts" / "generate_playlist.py").read_text(encoding="utf-8")
        self.assertNotIn("ostora_live_entries", source)
        self.assertNotIn("OSTORA_XTREAM_PASSWORD", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)

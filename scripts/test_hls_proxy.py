#!/usr/bin/env python3
"""Regression tests for signed HLS relative-URI handling."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from main import resolve_hls_reference, rewrite_manifest
from unittest.mock import patch
from starlette.requests import Request


class HlsReferenceTests(unittest.TestCase):
    def test_relative_segment_inherits_parent_signature(self):
        self.assertEqual(
            resolve_hls_reference("https://cdn.example/live/index.m3u8?token=abc", "seg-1.ts"),
            "https://cdn.example/live/seg-1.ts?token=abc",
        )

    def test_explicit_child_query_wins(self):
        self.assertEqual(
            resolve_hls_reference("https://cdn.example/live/index.m3u8?token=abc", "seg-1.ts?token=xyz"),
            "https://cdn.example/live/seg-1.ts?token=xyz",
        )

    def test_absolute_child_is_not_modified(self):
        self.assertEqual(
            resolve_hls_reference("https://cdn.example/live/index.m3u8?token=abc", "https://other.example/a.ts?sig=xyz"),
            "https://other.example/a.ts?sig=xyz",
        )

    def test_root_relative_child_inherits_signature(self):
        self.assertEqual(
            resolve_hls_reference("https://cdn.example/live/index.m3u8?token=abc", "/segments/1.ts"),
            "https://cdn.example/segments/1.ts?token=abc",
        )

    def test_master_media_and_key_uris_are_rewritten_with_signature(self):
        request = Request({
            "type": "http", "method": "GET", "scheme": "https",
            "server": ("api.example", 443), "client": ("127.0.0.1", 1234),
            "headers": [(b"host", b"api.example")], "path": "/", "raw_path": b"/", "query_string": b"",
        })
        manifest = "\n".join([
            "#EXTM3U",
            "#EXT-X-STREAM-INF:BANDWIDTH=1200000",
            "variant/index.m3u8",
            "#EXT-X-KEY:METHOD=AES-128,URI=\"keys/key.bin\"",
            "segments/001.ts",
        ])
        with patch("main.register_playback", side_effect=["variant-token", "key-token", "segment-token"]):
            rewritten = rewrite_manifest(
                manifest, "https://cdn.example/live/master.m3u8?sig=abc", {}, request
            )
        self.assertIn("https://api.example/play/variant-token", rewritten)
        self.assertIn('URI="https://api.example/play/key-token"', rewritten)
        self.assertIn("https://api.example/play/segment-token", rewritten)


if __name__ == "__main__":
    unittest.main(verbosity=2)

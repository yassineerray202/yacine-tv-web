#!/usr/bin/env python3
"""Regression tests for signed HLS relative-URI handling."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from main import resolve_hls_reference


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


if __name__ == "__main__":
    unittest.main(verbosity=2)

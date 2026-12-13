#!/usr/bin/env python3
"""Mocked playback regressions: /channel, /watch/, /play/ and manifest handling."""
from __future__ import annotations

import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import main  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from starlette.requests import Request  # noqa: E402


def make_request(path="/", method="GET"):
    return Request({
        "type": "http", "method": method, "scheme": "https",
        "server": ("api.example", 443), "client": ("127.0.0.1", 1234),
        "headers": [(b"host", b"api.example")], "path": path,
        "raw_path": path.encode(), "query_string": b"",
    })


class FakeResponse:
    def __init__(self, url, body=b"", content_type="application/vnd.apple.mpegurl", status_code=200):
        self.url = url
        self.content = body
        self.headers = {"content-type": content_type, "content-length": str(len(body))}
        self.status_code = status_code
        self.is_redirect = False
        self.is_permanent_redirect = False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise main.requests.HTTPError(str(self.status_code))

    def iter_content(self, chunk_size=65536):
        yield self.content

    def close(self):
        pass


class PlaybackRegressionTests(unittest.TestCase):
    def setUp(self):
        main.playback_targets.clear()

    def test_normalise_streams_skips_http_and_marks_dash(self):
        payload = {"data": [
            {"url": "http://legacy.example/live.m3u8", "name": "HTTP"},
            {"url": "https://cdn.example/live/index.mpd", "name": "DASH"},
            {"url": "https://cdn.example/live/index.m3u8", "name": "HLS"},
        ]}
        with patch("main.validate_public_url", side_effect=lambda v: v):
            streams = main.normalise_streams(payload, make_request())
        self.assertEqual([s["name"] for s in streams], ["DASH", "HLS"])
        self.assertEqual([s["type"] for s in streams], ["dash", "hls"])

    def test_watch_rejects_non_numeric_channel_id(self):
        with self.assertRaises(HTTPException) as ctx:
            main.watch_channel("../categories", make_request())
        self.assertEqual(ctx.exception.status_code, 400)

    def test_play_rejects_absolute_subpath_open_proxy(self):
        with patch("main.validate_public_url", side_effect=lambda v: v):
            token = main.register_playback("https://cdn.example/live/", {})
            with self.assertRaises(HTTPException) as ctx:
                main.play(token, make_request(), subpath="https://other.example/secret")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_watch_to_segment_mocked_end_to_end(self):
        manifest = b"#EXTM3U\n#EXT-X-TARGETDURATION:6\nseg-1.ts\n"
        segment = b"\x47\x40\x11\x10" + b"\x00" * 184
        catalogue = {"data": [
            {"url": "http://legacy.example/live.m3u8", "name": "HTTP"},
            {"url": "https://cdn.example/live/index.m3u8?sig=abc", "name": "HTTPS"},
        ]}

        def fake_get(url, headers, params=None, method="GET"):
            if url.endswith("seg-1.ts?sig=abc"):
                return FakeResponse(url, segment, "video/mp2t")
            return FakeResponse(url, manifest)

        with patch("main.api_request", return_value=catalogue), \
             patch("main.validate_public_url", side_effect=lambda v: v), \
             patch("main.safe_redirect_get", side_effect=fake_get):
            response = main.watch_channel("123", make_request("/watch/123"))
            body = response.body.decode()
            self.assertIn("https://api.example/play/", body)
            self.assertNotIn("cdn.example", body)
            token = body.strip().splitlines()[-1].rsplit("/", 1)[-1]
            seg_response = main.play(token, make_request(f"/play/{token}"))

            async def collect():
                return b"".join([chunk async for chunk in seg_response.body_iterator])

            chunks = asyncio.run(collect())
        self.assertEqual(chunks, segment)

    def test_manifest_rewrite_never_exposes_unproxyable_signed_uri(self):
        manifest = '#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="http://keys.example/key.bin?sig=secret"\nseg-1.ts\n'
        with self.assertRaises(HTTPException):
            main.rewrite_manifest(manifest, "https://cdn.example/live/index.m3u8", {}, make_request())


if __name__ == "__main__":
    unittest.main(verbosity=2)

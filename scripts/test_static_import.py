#!/usr/bin/env python3
"""Offline tests for static M3U import validation and playlist parsing."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("static_import", Path(__file__).with_name("import_external_m3u.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class StaticImportTests(unittest.TestCase):
    def test_rejects_http_and_embedded_credentials(self):
        for value in ("http://example.com/a.m3u", "https://user:pass@example.com/a.m3u"):
            with self.assertRaises(ValueError):
                mod.public_https_url(value)

    def test_rejects_private_dns_resolution(self):
        with patch.object(mod.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("10.0.0.2", 443))]):
            with self.assertRaises(ValueError):
                mod.public_https_url("https://feed.example/list.m3u")

    def test_parses_and_deduplicates_later_in_pipeline(self):
        with patch.object(mod, "public_https_url", side_effect=lambda u: u):
            entries = mod.parse_m3u(b'#EXTM3U\n#EXTINF:-1,News\nhttps://cdn.example/a.m3u8\n', "https://feed.example/list.m3u")
        self.assertEqual(entries, [("News", "https://cdn.example/a.m3u8")])

    def test_requires_extm3u(self):
        with self.assertRaises(ValueError):
            mod.parse_m3u(b"https://cdn.example/a.m3u8", "https://feed.example/list.m3u")

    def test_media_health_rejects_html_error_pages(self):
        self.assertFalse(mod.looks_like_media(b"<!doctype html><title>404</title>", "https://cdn.example/live.m3u8"))
        self.assertFalse(mod.looks_like_media(b'{"error":"not found"}', "https://cdn.example/live.m3u8"))

    def test_redirect_handler_rejects_unsafe_redirect_before_following(self):
        from urllib.request import Request
        handler = mod.PublicHTTPSRedirectHandler()
        request = Request("https://feed.example/start.m3u")
        with patch.object(mod, "public_https_url", side_effect=ValueError("Only public HTTPS URLs are allowed")) as validate:
            with self.assertRaises(ValueError):
                handler.redirect_request(request, None, 302, "Found", {}, "http://127.0.0.1/private.m3u")
        validate.assert_called_once()

    def test_media_health_accepts_hls_bom_and_transport_stream(self):
        self.assertTrue(mod.looks_like_media(b"\xef\xbb\xbf#EXTM3U\n#EXT-X-VERSION:3\n", "https://cdn.example/live.m3u8"))
        ts = bytes([0x47]) + bytes(187) + bytes([0x47]) + bytes(187)
        self.assertTrue(mod.looks_like_media(ts, "https://cdn.example/live.ts"))

    def test_media_health_accepts_mpeg_audio_frame_signature(self):
        self.assertTrue(mod.looks_like_media(b"\xff\xfb" + bytes(512), "https://cdn.example/live.mp3"))



if __name__ == "__main__":
    unittest.main()

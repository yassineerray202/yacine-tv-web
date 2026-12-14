#!/usr/bin/env python3
"""Parser-level regression tests for all generated static M3U variants."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from fastapi import HTTPException
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import scripts.generate_playlist as generator


def parse_m3u(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "#EXTM3U":
        raise AssertionError(f"{path.name}: missing #EXTM3U header")
    entries = []
    pending = None
    for line_number, raw in enumerate(lines[1:], start=2):
        line = raw.strip()
        if not line:
            raise AssertionError(f"{path.name}:{line_number}: blank line")
        if line.startswith("#EXTINF:"):
            if pending is not None:
                raise AssertionError(f"{path.name}:{line_number}: EXTINF without URL")
            pending = line
        elif line.startswith("#EXTVLCOPT:"):
            if pending is None:
                raise AssertionError(f"{path.name}:{line_number}: VLC option outside an entry")
        elif line.startswith('#'):
            if pending is None:
                raise AssertionError(f"{path.name}:{line_number}: unexpected directive {line.split(":", 1)[0]}")
        else:
            if pending is None:
                raise AssertionError(f"{path.name}:{line_number}: URL without EXTINF")
            entries.append((pending, line))
            pending = None
    if pending is not None:
        raise AssertionError(f"{path.name}: final EXTINF has no URL")
    return entries


class PlaylistFormatTests(unittest.TestCase):
    def test_albasha_provider_posts_o6_and_keeps_only_https(self):
        from backend import providers
        payload = [
            {"id": 1, "name": "Sports HD", "group_title": "Sports",
             "url": "https://cdn.example/live.m3u8", "logo": "https://img.example/logo.png",
             "user_agent": "PlayerUA", "refrens": "https://albashatv.site/"},
            {"id": 2, "name": "Legacy HTTP", "url": "http://192.0.2.10/live.ts"},
            {"id": 3, "name": "DRM", "url": "https://cdn.example/drm.mpd", "drm": True},
        ]
        response = type("Response", (), {
            "json": lambda self: payload,
            "raise_for_status": lambda self: None,
        })()
        with patch("backend.providers.requests.post", return_value=response) as post:
            entries, status = providers.albasha_live_entries()
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs["data"], {"method": "o6", "event": "view"})
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["provider"], "ALBASHA TV")
        self.assertEqual(entries[0]["group"], "Sports")
        self.assertEqual(entries[0]["headers"], {
            "User-Agent": "PlayerUA", "Referer": "https://albashatv.site/"
        })
        self.assertEqual(status["channels"], 1)

    def test_sarib_source_accepts_safe_public_https_and_rejects_secrets_or_drm(self):
        from backend import providers
        payload = {"channels": [
            {"id": 1, "name": "Public", "url": "https://streams.example/live.m3u8"},
            {"id": 2, "name": "HTTP", "url": "http://streams.example/live.m3u8"},
            {"id": 3, "name": "Token", "url": "https://streams.example/live.m3u8?token=secret"},
            {"id": 4, "name": "Credentials", "url": "https://user:pass@streams.example/live.m3u8"},
            {"id": 5, "name": "DRM", "url": "https://streams.example/live.mpd?drmLicense=abc"},
            {"id": 6, "name": "Private IP", "url": "https://127.0.0.1/live.m3u8"},
            {"id": 7, "name": "Player options", "url": "https://streams.example/live.m3u8|User-Agent=secret"},
            {"id": 8, "name": "Embedded key", "url": "https://streams.example/live.mpd?keys=deadbeef"},
        ]}
        response = type("Response", (), {"json": lambda self: payload, "raise_for_status": lambda self: None})()
        with patch("backend.providers.requests.get", return_value=response):
            entries, status = providers.sarib_channels_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["provider"], "Sarib TV")
        self.assertEqual(entries[0]["url"], "https://streams.example/live.m3u8")
        self.assertEqual(status["rejected"], 7)

    def test_ntv_source_extracts_live_hls_urls_from_json(self):
        from backend import providers
        payload = [{
            "id": "event-1", "title": "Team A vs Team B", "category": "Football",
            "live": True, "status": "live",
            "sources": [{
                "source": "falcon", "id": "event-1-ch1",
                "url": "https://livelive24.com/test.html?url=https%3A%2F%2Fcdn.example%2Flive%2Findex.m3u8",
                "channelName": "Stream HD [en]",
            }],
        }, {
            "id": "event-2", "title": "Not live", "category": "Football",
            "live": False, "status": "upcoming", "sources": [],
        }]
        response = type("Response", (), {
            "json": lambda self: payload,
            "raise_for_status": lambda self: None,
        })()
        with patch("backend.providers.requests.get", return_value=response) as get:
            entries, status = providers.ntv_live_entries()
        get.assert_called_once()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["provider"], "NTV Live")
        self.assertEqual(entries[0]["name"], "Team A vs Team B (Stream HD [en])")
        self.assertEqual(entries[0]["group"], "NTV | Football")
        self.assertEqual(entries[0]["url"], "https://cdn.example/live/index.m3u8")
        self.assertEqual(status["channels"], 1)

    def test_generated_playlists_use_only_sarib(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "public").mkdir()
            sarib = [{
                "provider": "Sarib TV", "id": "sarib-1", "name": "Sports One",
                "group": "Sports", "logo": "https://img.example/logo.png",
                "url": "https://origin.example/live/index.m3u8", "headers": {},
            }, {
                "provider": "Sarib TV", "id": "sarib-2", "name": "Movies One",
                "group": "Movies", "logo": "", "url": "https://origin.example/movie.m3u8",
                "headers": {},
            }]
            with (
                patch.object(generator, "ROOT", root),
                patch.object(generator, "sarib_channels_entries", return_value=(sarib, {"status": "ok"})),
                patch.object(generator, "ntv_live_entries", return_value=([{
                    "provider": "NTV Live", "id": "ntv-1", "name": "Live Match",
                    "group": "NTV | Football", "logo": "",
                    "url": "https://ntv.example/live.m3u8", "headers": {},
                }], {"status": "ok"})),
                patch.object(generator, "refresh_sarib_metadata", return_value={"channels": 2, "categories": 2}),
            ):
                generator.main()
            paths = [root / "public" / name for name in ("playlist.m3u", "smarters.m3u", "ottplayer.m3u")]
            parsed = {path.name: parse_m3u(path) for path in paths}
            for name, entries in parsed.items():
                self.assertEqual(len(entries), 3, name)
                self.assertIn("Sarib TV:sarib-1", entries[0][0])
                self.assertEqual(entries[0][1], "https://origin.example/live/index.m3u8")
                self.assertEqual(entries[2][1], "https://ntv.example/live.m3u8")
            smarters = (root / "public" / "smarters.m3u").read_text(encoding="utf-8")
            self.assertNotIn("#EXTVLCOPT:", smarters)
            all_text = (root / "public" / "playlist.m3u").read_text(encoding="utf-8")
            self.assertNotIn("ALBASHA", all_text)
            self.assertNotIn("Yacine TV", all_text)
            self.assertNotIn("Syria Live", all_text)
            self.assertIn("NTV | Football", all_text)



if __name__ == '__main__':
    unittest.main(verbosity=2)
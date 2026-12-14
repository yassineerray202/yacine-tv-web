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

    def test_sarib_source_only_emits_allowlisted_https_non_drm_channels(self):
        from backend import providers
        payload = {"channels": [
            {"id": 1, "name": "Allowed", "group": "Sports", "logo": "https://img.example/a.png", "url": "https://streams.example/live.m3u8"},
            {"id": 2, "name": "Not allowlisted", "url": "https://other.example/live.m3u8"},
            {"id": 3, "name": "DRM", "url": "https://streams.example/live.mpd?drmLicense=abc"},
            {"id": 4, "name": "Token URL", "url": "https://streams.example/live.m3u8?token=secret"},
            {"id": 5, "name": "HTTP", "url": "http://streams.example/live.m3u8"},
        ]}
        response = type("Response", (), {"json": lambda self: payload, "raise_for_status": lambda self: None})()
        with patch.dict(os.environ, {"SARIB_ALLOWED_STREAM_HOSTS": "streams.example"}), patch("backend.providers.requests.get", return_value=response):
            entries, status = providers.sarib_channels_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["provider"], "Sarib TV")
        self.assertEqual(entries[0]["url"], "https://streams.example/live.m3u8")
        self.assertEqual(status["rejected"], 4)

    def test_yacine_refresh_stops_after_shared_upstream_403(self):
        responses = [
            {"data": [{"id": "1", "name": "Sports"}]},
            {"data": [{"id": "101"}, {"id": "102"}]},
            HTTPException(
                status_code=502,
                detail="Yacine upstream API is unavailable. HTTPError: 403 Client Error: Forbidden",
            ),
        ]
        with patch.object(generator.yacine_api, "api_request", side_effect=responses) as request:
            with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
                generator.yacine_entries()
        # Categories, channel list, and one failed channel only. Do not
        # hammer the same blocked upstream for the remaining channel IDs.
        self.assertEqual(request.call_count, 3)

    def test_generated_playlists_pair_entries_and_keep_smarters_hygiene(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / 'public').mkdir()
            yacine = [
                {
                    'provider': 'Yacine TV', 'id': '101', 'name': 'Sports One',
                    'group': 'Sports', 'logo': 'https://img.example/logo.png',
                    'url': 'https://origin.example/live/index.m3u8?sig=private-token',
                    'headers': {'User-Agent': 'PlayerTest', 'Referer': 'https://origin.example/'},
                },
            ]
            other = [
                {
                    'provider': 'Syria Live', 'id': '202', 'name': 'News',
                    'group': 'News', 'logo': '',
                    'url': 'https://public.example/news/index.m3u8',
                    'headers': {'User-Agent': 'NewsPlayer'},
                },
            ]
            with (
                patch.object(generator, 'ROOT', root),
                patch.object(generator, 'yacine_entries', return_value=yacine),
                patch.object(generator, 'albasha_live_entries', return_value=([], {'status': 'test'})),
                patch.object(generator, 'syria_live_entries', return_value=(other, {'status': 'test'})),
                patch.dict(os.environ, {'PUBLIC_API_URL': ''}, clear=False),
            ):
                generator.main()

            paths = [root / 'public' / name for name in ('playlist.m3u', 'smarters.m3u', 'ottplayer.m3u')]
            parsed = {path.name: parse_m3u(path) for path in paths}
            for name, entries in parsed.items():
                self.assertEqual(len(entries), 2, name)
                ids = []
                for extinf, url in entries:
                    match = __import__('re').search(r'\btvg-id="([^"]+)"', extinf)
                    self.assertIsNotNone(match, (name, extinf))
                    ids.append(match.group(1))
                    if 'tvg-id="101"' in extinf:
                        self.assertEqual(url, 'https://origin.example/live/index.m3u8?sig=private-token', name)
                self.assertEqual(len(ids), len(set(ids)), f'{name}: duplicate tvg-id')

            smarters_text = (root / 'public' / 'smarters.m3u').read_text(encoding='utf-8')
            self.assertNotIn('#EXTVLCOPT:', smarters_text)
            playlist_text = (root / 'public' / 'playlist.m3u').read_text(encoding='utf-8')
            ott_text = (root / 'public' / 'ottplayer.m3u').read_text(encoding='utf-8')
            self.assertNotEqual(playlist_text, ott_text, 'playlist.m3u and ottplayer.m3u should have distinct formats')
            self.assertIn('#EXTVLCOPT:', playlist_text)
            self.assertNotIn('#EXTVLCOPT:', ott_text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
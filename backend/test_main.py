import base64
import json
import unittest
import time
from unittest.mock import patch

import main

from starlette.requests import Request
from main import API_BASES, data_list, decode_response, normalise_category, normalise_channel, rewrite_dash_manifest, playback_targets, watch_channel

class ApiDecodeTests(unittest.TestCase):
    def test_decodes_native_apk_timestamp_keyed_response(self):
        # Mirrors the APK's crpt(): fixed native prefix + response header "t".
        key = (main.YACINE_RESPONSE_PREFIX + "123456").encode("utf-8")
        plain = json.dumps({"data": [{"id": 7, "name": "Sports"}]}, separators=(",", ":")).encode()
        encrypted = bytes(value ^ key[index % len(key)] for index, value in enumerate(plain))
        body = base64.urlsafe_b64encode(encrypted).decode().rstrip("=")
        self.assertEqual(decode_response(body, "123456"), {"data": [{"id": 7, "name": "Sports"}]})

    def test_decodes_legacy_wrapper_unix_seconds_fallback(self):
        # aimadnet/yacinetv-api uses Unix seconds when response header "t" is absent.
        timestamp = str(int(time.time()))
        key = (main.YACINE_RESPONSE_PREFIX + timestamp).encode("utf-8")
        plain = json.dumps({"data": [{"id": 8, "name": "Legacy"}]}, separators=(",", ":")).encode()
        encrypted = bytes(value ^ key[index % len(key)] for index, value in enumerate(plain))
        body = base64.b64encode(encrypted).decode()
        response = type("Response", (), {"headers": {}, "text": body, "raise_for_status": lambda self: None})()
        with patch("main.session.get", return_value=response), patch("main.time.time", return_value=float(timestamp)):
            payload = main.api_request("categories")
        self.assertEqual(payload, {"data": [{"id": 8, "name": "Legacy"}]})

    def test_rejects_invalid_native_response(self):
        with self.assertRaises((ValueError, json.JSONDecodeError)):
            decode_response("not-valid-base64!", "123456")

    def test_data_list_accepts_wrapped_payload(self):
        self.assertEqual(data_list({"data": [{"id": 1}]}), [{"id": 1}])

    def test_category_and_channel_normalization(self):
        self.assertEqual(normalise_category({"id": 4, "name": "Sports"}), {"id": "4", "name": "Sports"})
        self.assertEqual(
            normalise_channel({"id": 9, "name": "Channel 9", "logo": "logo.png"}, "4"),
            {"id": "9", "name": "Channel 9", "categoryId": "4", "logo": "logo.png"},
        )

    def test_source_code_api_hosts_are_in_candidates(self):
        self.assertIn("https://def33.ycnapi.com/api", API_BASES)
        self.assertIn("https://def11.ycnapi.com/api", API_BASES)
        self.assertIn("https://deft.yacinelive.com/api", API_BASES)

    def test_dash_manifest_base_url_is_routed_through_proxy(self):
        request = Request({
            "type": "http", "method": "GET", "scheme": "https",
            "server": ("site.example", 443), "client": ("127.0.0.1", 1234),
            "headers": [(b"host", b"site.example")], "path": "/", "raw_path": b"/", "query_string": b"",
        })
        manifest = '<MPD xmlns="urn:mpeg:dash:schema:mpd:2011"><Period><AdaptationSet><Representation><SegmentTemplate media="seg-$Number$.m4s" initialization="init.mp4"/></Representation></AdaptationSet></Period></MPD>'
        with patch("main.validate_public_url", side_effect=lambda value: value):
            rewritten = rewrite_dash_manifest(manifest, "https://cdn.example/live/index.mpd", {"Referer": "https://site.example/"}, request)
        self.assertIn("https://site.example/play/", rewritten)
        self.assertIn('media="seg-$Number$.m4s"', rewritten)
        self.assertTrue(playback_targets)

    def test_watch_skips_http_candidate_and_uses_next_https_server(self):
        request = Request({
            "type": "http", "method": "GET", "scheme": "https",
            "server": ("site.example", 443), "client": ("127.0.0.1", 1234),
            "headers": [(b"host", b"site.example")], "path": "/", "raw_path": b"/", "query_string": b"",
        })
        payload = {"data": [
            {"url": "http://legacy.example/live.m3u8", "name": "HTTP"},
            {"url": "https://cdn.example/live.m3u8", "name": "HTTPS"},
        ]}
        with patch("main.api_request", return_value=payload), patch("main.register_playback", return_value="valid-token") as register, patch("main.play", return_value="played") as play_request:
            result = watch_channel("123", request)
        self.assertEqual(result, "played")
        register.assert_called_once_with("https://cdn.example/live.m3u8", {})
        play_request.assert_called_once_with("valid-token", request)
if __name__ == "__main__":
    unittest.main()

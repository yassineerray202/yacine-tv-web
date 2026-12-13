import base64
import json
import unittest
from unittest.mock import patch

import main

from starlette.requests import Request
from main import API_BASES, data_list, decode_response, normalise_category, normalise_channel, rewrite_dash_manifest, playback_targets

class ApiDecodeTests(unittest.TestCase):
    def test_decodes_timestamp_keyed_response(self):
        test_key = "unit-test-only-key"
        key = (test_key + "123456").encode("utf-8")
        plain = json.dumps({"data": [{"id": 7, "name": "Sports"}]}).encode()
        encrypted = bytes(value ^ key[index % len(key)] for index, value in enumerate(plain))
        body = base64.b64encode(encrypted).decode()
        with patch.object(main, "BASE_KEY", test_key):
            self.assertEqual(decode_response(body, "123456"), {"data": [{"id": 7, "name": "Sports"}]})

    def test_data_list_accepts_wrapped_payload(self):
        self.assertEqual(data_list({"data": [{"id": 1}]}), [{"id": 1}])

    def test_category_and_channel_normalization(self):
        self.assertEqual(normalise_category({"id": 4, "name": "Sports"}), {"id": "4", "name": "Sports"})
        self.assertEqual(
            normalise_channel({"id": 9, "name": "Channel 9", "logo": "logo.png"}, "4"),
            {"id": "9", "name": "Channel 9", "categoryId": "4", "logo": "logo.png"},
        )

    def test_source_code_api_hosts_are_in_candidates(self):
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

if __name__ == "__main__":
    unittest.main()

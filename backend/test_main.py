import base64
import json
import unittest

from main import API_BASES, data_list, decode_response, normalise_category, normalise_channel

class ApiDecodeTests(unittest.TestCase):
    def test_decodes_timestamp_keyed_response(self):
        key = ("c!xZj+N9&G@Ev@vw" + "123456").encode("utf-8")
        plain = json.dumps({"data": [{"id": 7, "name": "Sports"}]}).encode()
        encrypted = bytes(value ^ key[index % len(key)] for index, value in enumerate(plain))
        body = base64.b64encode(encrypted).decode()
        self.assertEqual(decode_response(body, "123456"), {"data": [{"id": 7, "name": "Sports"}]})

    def test_data_list_accepts_wrapped_payload(self):
        self.assertEqual(data_list({"data": [{"id": 1}]}), [{"id": 1}])

    def test_category_and_channel_normalization(self):
        self.assertEqual(normalise_category({"id": 4, "name": "Sports"}), {"id": "4", "name": "Sports"})
        self.assertEqual(
            normalise_channel({"id": 9, "name": "Channel 9", "logo": "logo.png"}, "4"),
            {"id": "9", "name": "Channel 9", "categoryId": "4", "logo": "logo.png"},
        )

    def test_apk_discovered_api_host_is_in_candidates(self):
        self.assertIn("https://def33.ycnapi.com/api", API_BASES)

if __name__ == "__main__":
    unittest.main()

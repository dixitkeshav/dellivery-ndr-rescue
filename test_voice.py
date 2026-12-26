import json
import os
import unittest
from unittest.mock import MagicMock, patch
import voice


class Voice(unittest.TestCase):
    def test_connection(self):
        settings = dict(host="api.exotel.com", sid="test", key="key", token="private")
        fetch = MagicMock()
        response = fetch.return_value.__enter__.return_value
        response.status = 200
        response.headers.get_content_type.return_value = "application/json"
        with patch.dict(os.environ, EXOTEL_CONFIG=json.dumps(settings)):
            self.assertEqual(voice.verify(fetch), "authenticated")
            req = fetch.call_args.args[0]
            self.assertEqual(req.get_method(), "GET")
            self.assertNotIn("private", req.full_url)
            response.read.assert_not_called()
            fetch.side_effect = voice.error.HTTPError("url", 403, "private", {}, None)
            self.assertEqual(voice.verify(fetch), "HTTP 403")

    def test_restrict_host(self):
        fetch = MagicMock()
        with patch.dict(
            os.environ, EXOTEL_CONFIG='{"host":"example.org","sid":"test"}'
        ):
            self.assertEqual(voice.verify(fetch), "invalid configuration")
        fetch.assert_not_called()

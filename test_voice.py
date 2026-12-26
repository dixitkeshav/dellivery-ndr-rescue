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


class Trial(unittest.TestCase):
    def setUp(self):
        os.environ["DB"] = ":memory:"
        os.environ.pop("DATABASE_URL", None)
        import rescue as r

        self.r = r
        self.phone = "+919000000000"
        self.c = r.start(
            dict(
                awb="TEST",
                customer=dict(phone=self.phone),
                brand="QA",
                address={},
                reason_code="ADDRESS_ISSUE",
            ),
            "voice-test",
            "desk",
        )
        self.c.update(reminded=100, created=1)
        self.grant = dict(
            phone=self.phone,
            case=self.c["id"],
            caller="08000000000",
            flow="123",
            language="en",
            consent=True,
            callback="t" * 40,
            expires=2000,
        )
        env = patch.dict(
            os.environ,
            VOICE_TRIAL="1",
            SANDBOX_FEED="0",
            TMS_KEY="voice-test",
            VOICE_GRANT=json.dumps(self.grant),
            REMINDER_SECONDS="600",
            EXOTEL_CONFIG=json.dumps(
                dict(key="x", token="y", host="api.exotel.com", sid="test")
            ),
        )
        env.start()
        self.addCleanup(env.stop)

    def test_gates(self):
        for change in [
            dict(scope="eval"),
            dict(key="demo"),
            dict(state="Human"),
            dict(state="Stopped"),
            dict(reminded=None),
            dict(events=[[1, "Customer", "hello"]]),
            dict(voice_attempt=1),
        ]:
            self.assertIsNone(voice.trial_request(dict(self.c, **change), 1000))
        for change in [
            dict(consent=False),
            dict(callback=""),
            dict(expires=900),
            dict(phone="+919000000001"),
            dict(case="other"),
            dict(language="ta"),
        ]:
            with patch.dict(
                os.environ, VOICE_GRANT=json.dumps(dict(self.grant, **change))
            ):
                self.assertIsNone(voice.trial_request(self.c, 1000))
        for change in [dict(SANDBOX_FEED="1"), dict(VOICE_TRIAL="0")]:
            with patch.dict(os.environ, **change):
                self.assertIsNone(voice.trial_request(self.c, 1000))

    def test_one_attempt_after_timeout(self):
        with (
            patch.object(self.r.time, "time", return_value=1000),
            patch.object(
                self.r, "api", return_value=dict(status="NDR", opted_out=False)
            ),
            patch.object(voice.request, "build_opener") as opener,
        ):
            opener.return_value.open.side_effect = TimeoutError()
            self.r.tick(self.c)
            stored = self.r.load(self.c["id"])
            self.r.tick(stored)
            self.assertEqual(stored["state"], "Human")
            opener.return_value.open.assert_called_once()
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_method(), "POST")
            self.assertIn(b"Record=false", req.data)
            self.assertNotIn(self.phone, str(stored["events"]))

    def test_remote_stop(self):
        with (
            patch.object(self.r.time, "time", return_value=1000),
            patch.object(
                self.r, "api", return_value=dict(status="NDR", opted_out=True)
            ),
            patch.object(voice, "dispatch") as dial,
            patch.object(self.r, "suppress") as stop,
        ):
            self.r.tick(self.c)
            stop.assert_called_once()
            dial.assert_not_called()

    def respond(self, digit, **kw):
        import ivr
        from urllib.parse import urlencode

        proof = "t" * 40
        fields = dict(CallSid="fixture", digits=digit, proof=proof)
        fields.update(kw)
        start = MagicMock()
        with (
            patch.dict(
                os.environ, VOICE_GRANT=json.dumps(dict(self.grant, callback=proof))
            ),
            patch.object(ivr.time, "time", return_value=1000),
        ):
            ivr.application(
                dict(
                    REQUEST_METHOD="GET",
                    PATH_INFO="/voice/response",
                    QUERY_STRING=urlencode(fields),
                ),
                start,
            )
        return start.call_args.args[0]

    def reserved(self):
        self.c.update(
            state="Human",
            voice_sid=self.r.storage.digest("fixture"),
            voice_attempt=950,
            reason="CUSTOMER_NOT_REACHABLE",
        )
        self.r.event(self.c, "System", "No reply • desk review")
        self.c["voice_event_count"] = len(self.c["events"])
        self.r.save(self.c)

    def test_morning(self):
        self.reserved()
        with patch.object(self.r, "api") as api:
            self.assertEqual(self.respond('"1"'), "200 OK")
            self.assertEqual(self.respond("1"), "200 OK")
            self.assertEqual(self.respond("2"), "403 Forbidden")
            c = self.r.load(self.c["id"])
            self.assertEqual(c["state"], "Confirming")
            self.assertEqual(c["proposal"][1]["slot"], "morning")
            api.assert_not_called()

    def test_person(self):
        self.reserved()
        self.assertEqual(self.respond("2"), "200 OK")
        self.assertEqual(self.r.load(self.c["id"])["state"], "Human")

    def test_bad_callback(self):
        self.reserved()
        for params in [dict(proof="bad"), dict(CallSid="other")]:
            self.assertEqual(self.respond("9", **params), "403 Forbidden")
        self.assertEqual(self.respond("7"), "403 Forbidden")
        self.assertNotIn("voice_choice", self.r.load(self.c["id"]))

    def test_voice_stop(self):
        self.reserved()
        with patch.object(self.r, "suppress") as stop:
            self.assertEqual(self.respond("9"), "200 OK")
            stop.assert_called_once()
            self.assertEqual(self.r.load(self.c["id"])["state"], "Stopped")

    def test_worker_to_keypad(self):
        with (
            patch.object(self.r.time, "time", return_value=1000),
            patch.object(
                self.r, "api", return_value=dict(status="NDR", opted_out=False)
            ),
            patch.object(voice, "dispatch", return_value="fixture") as dial,
        ):
            self.r.tick(self.c)
            self.assertEqual(self.respond("2"), "200 OK")
            self.r.tick(self.r.load(self.c["id"]))
            dial.assert_called_once()
            self.assertEqual(self.r.load(self.c["id"])["voice_choice"], "2")

    def test_late_response(self):
        self.reserved()
        self.r.event(self.c, "Desk", "Handling this")
        self.r.save(self.c)
        self.assertEqual(self.respond("1"), "403 Forbidden")
        self.c["voice_attempt"] = 500
        self.r.save(self.c)
        self.assertEqual(self.respond("9"), "403 Forbidden")

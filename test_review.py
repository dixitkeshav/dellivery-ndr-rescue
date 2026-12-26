"""Regression cases from the independent December review."""

import os

os.environ["DB"] = ":memory:"
os.environ.pop("DATABASE_URL", None)
import threading, unittest, json, io
from datetime import date
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import rescue as r
import server, storage, language

base = "/api/eval/conversations"
row = dict(
    awb="T1",
    brand="Test",
    address={"city": "Mumbai"},
    reason_code="ADDRESS_ISSUE",
    customer={},
)


class Review(unittest.TestCase):
    def setUp(self):
        for name in ["jobs", "lookup", "chats", "preferences", "suppression"]:
            storage.query("delete from " + name)
        for p in [
            patch.dict(
                os.environ,
                {
                    "ENABLE_EVAL": "1",
                    "PUBLIC_DEMO": "1",
                    "TMS_KEY": "desk",
                    "OPS_TOKEN": "admin",
                },
            ),
            patch.object(r, "today", return_value=date(2026, 12, 26)),
        ]:
            p.start()
            self.addCleanup(p.stop)
        self.c = r.start(row, "demo")

    def talk(self, t):
        return (r.turn(self.c, t) or [{"text": ""}])[0]["text"]

    def test_substrings(self):
        self.talk("Hello")
        assert self.c["state"] == "Waiting"
        assert "house number" in self.talk("The address does not match")
        assert "Monday, 28 December evening" in self.talk(
            "I am free day after tomorrow evening"
        )
        for t in [
            "Not today evening, I’m out",
            "do not cancel",
            "No",
            "not free on Monday morning",
        ]:
            self.talk(t)
            assert "proposal" not in self.c

    def test_language_slots(self):
        for t, y in [
            ("Monday morning", "Yes please"),
            ("somvar subah", "haan ji"),
            ("सोमवार सुबह", "जी हाँ"),
            ("திங்கட்கிழமை காலை", "ஆமாம்"),
            ("28 December morning", "Yes, please!"),
            ("December 28 morning", "yes"),
        ]:
            self.c = r.start(row, "demo")
            self.talk(t)
            assert self.c["proposal"][1]["date"] == "2026-12-28", t
            self.talk(y)
            assert self.c["state"] == "Resolved", y

    def test_partial_and_corrections(self):
        self.talk("Evening")
        self.talk("day after tomorrow")
        assert self.c["proposal"][1]["slot"] == "evening"
        self.talk("Sunday")
        assert not self.c.get("proposal")
        self.talk("not today evening")
        self.talk("yes")
        assert not self.c.get("action")
        self.talk("28 December")
        self.talk("morning please")
        assert self.c["proposal"][1]["slot"] == "morning"

    def test_full_address(self):
        for line, landmark, city, pin in [
            ("House 7, Hill Road", "City Mall", "Pune", "411021"),
            ("Flat 34, New Street", "Metro", "Chennai", "600020"),
            ("B-17, Green Park", "City Centre", "Delhi", "110016"),
        ]:
            for fmt in [
                f"{line}, near {landmark}, {city}, {pin}",
                f"{line}, near {landmark}, city: {city}, {pin}",
                f"{line}, {city}, near {landmark}, {pin}",
                f"{line}, near {landmark}, {city} - {pin}",
            ]:
                self.c = r.start(row, "demo")
                self.talk(fmt)
                assert self.c["proposal"][1] == dict(
                    line1=line, landmark=landmark, city=city, pincode=pin
                ), (fmt, self.c["draft"])

    def test_steps(self):
        for t in ["House 7, Hill Road", "near City Mall", "Pune", "411021"]:
            self.talk(t)
        assert self.c["proposal"][1] == dict(
            line1="House 7, Hill Road",
            city="Pune",
            landmark="City Mall",
            pincode="411021",
        )
        assert "day" in self.talk("yes please")
        assert self.c["state"] == "Waiting" and "done" not in self.c
        self.talk("Monday evening")
        self.talk("yes")
        assert self.c["action"] == "reattempt"

    def test_refusal(self):
        self.talk("I never ordered this")
        self.talk("Yes please")
        assert self.c["action"] == "rto"

    def test_contact(self):
        for x in ["बंद करो", "रोको", "wrong number", "कृपया संदेश मत भेजो"]:
            self.c = r.start(row, "demo")
            self.talk(x)
            assert self.c["state"] == "Stopped", x
        for x in [
            "I want to talk to a real person",
            "I already received the parcel",
            "could i speak to someone real",
        ]:
            self.c = r.start(row, "demo")
            self.talk(x)
            assert self.c["state"] == "Human", x
        for x in ["बकवास बंद कर", "bewakoof ho kya"]:
            self.c = r.start(row, "demo")
            self.talk(x)
            assert self.c["state"] == "Closed"

    def test_pin(self):
        self.c = r.start(row, "real")
        with patch.object(r, "api", return_value={"serviceable": False}):
            assert "don’t deliver" in self.talk("House 1, near Park, 999999")
            assert "do not match" in self.talk("House 1, near Park, Delhi, 600020")
            assert "proposal" not in self.c

    def test_policy_and_privacy(self):
        visitor = "d" * 48

        def call(path, **b):
            return r.route("/" + path, b, "demo", visitor)

        target = call("list")[0]
        call(
            "brand-save",
            brand=target["brand"],
            settings=json.dumps(
                dict(
                    lang="Hindi",
                    tone="Formal",
                    actions=["Reattempt"],
                    hours="10:00 - 18:00",
                )
            ),
        )
        assert "Delivery support" in call("detail", id=target["id"])[1][2]
        call("chat", id=target["id"], text="cancel 9876543210")
        assert "9876543210" not in str(call("detail", id=target["id"]))
        assert r.load(target["id"])["state"] == "Human"
        with self.assertRaises(KeyError):
            call("audit", id=target["id"])

    def request(self, path, **body):
        data = json.dumps(body).encode()
        codes = []
        out = server.application(
            dict(
                PATH_INFO=path,
                REQUEST_METHOD="POST",
                CONTENT_TYPE="application/json",
                CONTENT_LENGTH=str(len(data)),
                **{"wsgi.input": io.BytesIO(data)},
            ),
            lambda status, h: codes.append(status),
        )
        assert codes[0] == "200 OK", codes
        return json.loads(out[0])

    def test_nonblocking(self):
        waiting = threading.Event()
        release = threading.Event()

        def remote(k, path, *args):
            if k == "slow":
                waiting.set()
                release.wait(4)
            return (
                dict(data=[row])
                if path.startswith("ndr")
                else dict(status="NDR", opted_out=False)
            )

        with patch.object(r, "api", side_effect=remote), ThreadPoolExecutor(3) as pool:
            pending = pool.submit(self.request, base, tms_api_key="slow", awb="T1")
            assert waiting.wait(1)
            try:
                fast = pool.submit(self.request, base, tms_api_key="fast", awb="T1")
                assert fast.result(timeout=1)["messages"]
            finally:
                release.set()
            assert pending.result()["messages"]

    def test_address_write_and_confirmation_race(self):
        writes = []
        state = {"status": "NDR", "opted_out": False, "address": {}}

        def remote(k, path, data=None, idem=None):
            if path.startswith("ndr"):
                return dict(data=[row])
            if path.startswith("pincodes"):
                return {"serviceable": True}
            if data:
                writes.append(path)
                if path.endswith("/address"):
                    state.update(address=data)
                else:
                    state.update(
                        status="REATTEMPT_SCHEDULED",
                        next_attempt={key: data[key] for key in ["date", "slot"]},
                    )
                raise TimeoutError()
            return state

        with patch.object(r, "api", side_effect=remote):
            cid = self.request(base, tms_api_key="independent", awb="T1")[
                "conversation_id"
            ]

            def send(text):
                return self.request(base + "/" + cid + "/messages", text=text)

            send("House 7, Hill Road, near City Mall, Pune, 411021")
            assert "day" in send("yes please")["messages"][0]["text"]
            assert state["address"] == dict(
                line1="House 7, Hill Road",
                landmark="City Mall",
                city="Pune",
                pincode="411021",
            )
            send("Monday morning")
            with ThreadPoolExecutor(4) as pool:
                list(pool.map(send, ["yes"] * 4))
            assert writes == ["shipments/T1/address", "shipments/T1/reattempt"]
            assert state["next_attempt"] == dict(date="2026-12-28", slot="morning")
            result = self.request("/audit", id=cid)
            assert result["outcome"] == "reattempt" and "Hill Road" not in str(result)

    def test_separate_limits(self):
        assert all(
            r.ws.limit("/list", {}, dict(HTTP_X_VISITOR="one")) for _ in range(240)
        )
        assert not r.ws.limit("/list", {}, dict(HTTP_X_VISITOR="one"))
        assert r.ws.limit("/list", {}, dict(HTTP_X_VISITOR="two"))
        assert r.ws.limit(base, dict(tms_api_key="testing"), dict(HTTP_X_VISITOR="one"))

    def test_model(self):
        assert language.classify("could I speak to someone real") == "person"
        assert language.classify("call me 9876543210") is None

    def test_migration(self):
        import sys, subprocess, tempfile, secrets
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp:
            env = dict(os.environ, DB=temp + "/source", DATA_KEY=secrets.token_hex(32))

            def run(*args, ok=True):
                res = subprocess.run(
                    [sys.executable, *args], env=env, capture_output=True
                )
                assert (res.returncode == 0) == ok, res.stderr

            run(
                "-c",
                "import rescue as r;c=r.start("
                + repr(row)
                + ",'secret_tenant');r.storage.suppress('opaque');r.storage.configure('policy',{'enabled':True})",
            )
            snap = temp + "/snapshot.rescue"
            run("migrate.py", "export", snap)
            assert b"secret_tenant" not in Path(snap).read_bytes()
            env["DB"] = temp + "/new"
            run("migrate.py", "verify", snap)
            run("migrate.py", "restore", snap)
            run("migrate.py", "restore", snap, ok=False)
            run(
                "-c",
                "import storage as s;assert s.allchats()[0]['key']=='secret_tenant' and s.blocked('opaque') and s.setting('policy')['enabled'] and len(s.query('select * from jobs'))==1",
            )
            env["DATA_KEY"] = secrets.token_hex(32)
            run("migrate.py", "verify", snap, ok=False)

    def test_shared_desk_with_private_demo(self):
        with patch.dict(os.environ, {"SANDBOX_FEED": "1"}):
            storage.configure("feed-key", "desk")
            with patch.object(
                r,
                "api",
                return_value=dict(data=[dict(row, customer={"phone": "9876543210"})]),
            ):
                r.sync([], "open", 1)
            data = r.route("/feed", {}, "")
            assert data["count"] == 1 and "9876543210" not in str(data)
            assert len(r.route("/list", {}, "demo", "a" * 48)) == 5
            assert len(r.route("/list", {}, "admin")) == 1
            assert not r.route("/feed", {}, "")["shipments"][0].get("id")

    def test_persistent_failure(self):
        self.c = r.start(row, "fresh")

        def remote(key, path, data=None, idem=""):
            if data:
                raise r.http.HTTPError(path, 500, "internal", {}, None)
            return dict(status="NDR", next_attempt=None)

        with patch.object(r, "api", side_effect=remote), patch.object(r.time, "sleep"):
            self.talk("Monday morning")
            assert "unverified" in self.talk("yes")
            assert self.c["state"] == "Pending" and "done" not in self.c
            assert (
                len([e for e in self.c["events"] if e[1] == "Error" and e[2] == "500"])
                == 3
            )

    def test_48_isolated_sessions(self):
        def remote(k, path, *args):
            if path.startswith("ndr"):
                return {"data": [dict(row, awb=path.split("=")[1])]}
            return dict(status="NDR", opted_out=False)

        def play(i):
            c = self.request(base, tms_api_key="session-" + str(i), awb="A" + str(i))
            for turn in [
                "Hello",
                "I am free day after tomorrow evening",
                "Not today evening, I am out",
                "The address does not match",
                "human please",
            ]:
                assert self.request(
                    base + "/" + c["conversation_id"] + "/messages", text=turn
                )["messages"]
            return c["conversation_id"]

        with patch.object(r, "api", side_effect=remote), ThreadPoolExecutor(12) as pool:
            assert len(set(pool.map(play, range(48)))) == 48


class Receipt(unittest.TestCase):
    def test_only_verified_retry(self):
        c = dict(
            id="fixture",
            key="private",
            state="Resolved",
            action="reattempt",
            done=123,
            proposal=[
                "reattempt",
                dict(date="2026-12-28", slot="morning", note="private"),
            ],
            events=[[1, "Attempt", "reattempt"]],
        )
        self.assertNotIn("booking", r.chat_receipt(c, []))
        c["events"].append([2, "Verified", "reattempt"])
        receipt = r.chat_receipt(c, [])["booking"]
        self.assertEqual(set(receipt), {"day", "slot", "uid", "stamp", "demo"})
        self.assertFalse(receipt["demo"])
        self.assertEqual(receipt["uid"], r.chat_receipt(c, [])["booking"]["uid"])
        for state in ("Stopped", "Pending", "Failed", "Confirming"):
            self.assertNotIn("booking", r.chat_receipt(dict(c, state=state), []))
        self.assertNotIn("booking", r.chat_receipt(dict(c, action="address"), []))

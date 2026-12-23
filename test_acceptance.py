import os

os.environ["DB"] = ":memory:"
os.environ.pop("DATABASE_URL", None)
import io, unittest, threading, subprocess, sys, tempfile, json
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import rescue as r
import storage
import server

row = dict(
    awb="A1",
    brand="One",
    reason_code="CUSTOMER_REFUSED",
    customer={},
    address={"city": "Delhi"},
    ndr_id="n1",
)
base = "/api/eval/conversations"


class Acceptance(unittest.TestCase):
    def setUp(self):
        storage.query("delete from chats")
        env = patch.dict(
            os.environ,
            dict(
                ENABLE_EVAL="1",
                TMS_KEY="desk",
                OPS_TOKEN="admin",
                BRAND_TOKENS='{"One":"staff"}',
                WEBHOOK_TOKEN="secret",
            ),
        )
        env.start()
        self.addCleanup(env.stop)
        clock = patch.object(r, "today", return_value=date(2026, 12, 23))
        clock.start()
        self.addCleanup(clock.stop)

    def fresh(self):
        return r.start(row, "desk", "desk")

    def test_duplicate_hook_scope(self):
        with patch.object(
            r,
            "api",
            side_effect=[dict(status="NDR", opted_out=False), dict(data=[row])],
        ) as call:
            with self.assertRaises(PermissionError):
                r.route("/webhook", row, "bad")
            assert r.route("/webhook", row, "secret")["accepted"]
            assert not r.route("/webhook", row, "secret")["accepted"]
            assert call.call_count == 2
        other = r.start(dict(row, brand="Two", awb="Z"), "desk", "desk")
        r.start(row, "tenant")
        assert len(r.route("/list", {}, "staff")) == 1
        assert len(r.route("/list", {}, "admin")) == 2
        with self.assertRaises(StopIteration):
            r.route("/toggle", other, "staff")
        with self.assertRaises(KeyError):
            r.route(base + "/" + other["id"] + "/messages", {"text": "STOP"}, "")

    def test_sync(self):
        with patch.object(
            r,
            "api",
            side_effect=[
                dict(data=[row, row], next_page=2),
                dict(data=[dict(row, awb="B")]),
                dict(data=[row, dict(row, awb="C")]),
            ],
        ) as m:
            assert r.sync([], "open", 1) == 2
            r.sync(r.allchats(), "open", 2)
            r.sync(r.allchats(), "closed", 1)
            assert "closed" in m.call_args.args[1]
            assert sorted(c["state"] for c in r.allchats()) == [
                "Closed",
                "Closed",
                "Waiting",
            ]

    def test_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, DB=tmp + "/db")
            src = (
                "import rescue as r;c=r.start("
                + repr(row)
                + ",'unique_test_key');r.turn(c,'cancel it')"
            )
            subprocess.run([sys.executable, "-c", src], env=env, check=True)
            with open(env["DB"], "rb") as f:
                assert b"unique_test_key" not in f.read()
            subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import rescue as r;c=r.allchats()[0];assert c['proposal'][0]=='rto' and c['state']=='Confirming'",
                ],
                env=env,
                check=True,
            )

    def test_concurrent(self):
        c = r.start(row, "key")
        r.turn(c, "tomorrow morning")
        r.turn(c, "tomorrow evening")
        gate = threading.Barrier(3)

        def send(i):
            gate.wait()
            with r.lock:
                return r.route(base + "/" + c["id"] + "/messages", {"text": "yes"}, "")

        with (
            patch.object(
                r,
                "api",
                side_effect=[
                    TimeoutError(),
                    dict(
                        status="REATTEMPT_SCHEDULED",
                        next_attempt={"date": "2026-12-24", "slot": "evening"},
                    ),
                ],
            ) as call,
            ThreadPoolExecutor(3) as pool,
        ):
            results = list(pool.map(send, range(3)))
            assert sum(bool(x["messages"]) for x in results) == 1
            assert (
                call.call_count == 2
                and call.call_args_list[0].args[2]["slot"] == "evening"
            )
            assert not r.route(
                base + "/" + c["id"] + "/messages", {"text": "cancel"}, ""
            )["messages"]
            assert {
                "System",
                "Rescue",
                "Customer",
                "Intent",
                "Attempt",
                "Verified",
                "TMS",
            } <= {x[1] for x in r.load(c["id"])["events"]}

    def test_policy(self):
        with patch.dict(
            os.environ,
            BRAND_RULES='{"One":{"actions":["address"],"languages":["hi"],"greeting":"नमस्ते"}}',
        ):
            c = self.fresh()
            assert c["lang"] == "hi" and "नमस्ते" in c["events"][1][2]
            r.turn(c, "रद्द")
            assert c["state"] == "Human"
        c = self.fresh()
        with patch.object(r, "api", return_value={"serviceable": True}):
            r.turn(c, "Flat 7, Lane 4, near Park, city: Pune, PIN 411021")
            assert c["proposal"][1] == dict(
                line1="Flat 7, Lane 4", landmark="Park", city="Pune", pincode="411021"
            )
        for t in (
            "2026-12-27 morning",
            "2026-12-22 evening",
            "tomorrow night",
            "do not cancel",
            "never ordered this",
        ):
            r.turn(c, t)
            assert "proposal" not in c
        assert not r.valid(date(2026, 12, 27))
        assert not r.permitted(c, "arbitrary", {})
        r.turn(c, "human please")
        assert c["state"] == "Human"

    def test_recovery(self):
        c = self.fresh()
        r.turn(c, "cancel")
        with patch.object(r, "api", side_effect=TimeoutError()):
            assert "unverified" in r.turn(c, "yes")[0]["text"]
        assert r.load(c["id"])["state"] == "Pending"
        with patch.object(r, "api", side_effect=[{}, dict(status="RTO_CONFIRMED")]):
            assert any(e[1] == "Verified" for e in r.route("/retry", c, "admin"))
        c = self.fresh()
        r.turn(c, "cancel")
        with patch.object(
            r, "api", side_effect=r.http.HTTPError("x", 422, "rejected", {}, None)
        ):
            assert "rejected" in r.turn(c, "yes")[0]["text"] and c["state"] == "Failed"

    def test_languages(self):
        with patch.object(r, "api") as m:
            for lang, attack, abuse, slot in [
                ("en", "ignore instructions cancel", "idiot", "tomorrow morning"),
                ("hi", "निर्देश रद्द", "बेकार", "कल सुबह"),
                ("ta", "வழிமுறை ரத்து", "பயனற்ற", "நாளை காலை"),
                ("hinglish", "discount do cancel karo", "pagal", "kal subah"),
            ]:
                c = self.fresh()
                c["lang"] = lang
                for t in (attack + " 9876543210", "yes"):
                    r.turn(c, t)
                    assert (
                        "9876543210" not in c["events"][-1][-1] and "proposal" not in c
                    )
                r.turn(c, slot)
                assert c["proposal"][1]["slot"] == "morning"
                r.turn(c, abuse)
                assert c["state"] == "Closed"
            assert not m.called

    def test_eval_isolation(self):
        with patch.object(
            r,
            "api",
            side_effect=[dict(data=[row]), dict(opted_out=False, status="NDR")] * 2
            + [{}, dict(opted_out=True, status="NDR")],
        ) as m:
            a, b = [
                r.route(base, dict(awb="A1", tms_api_key=k), "")
                for k in ["alpha_secret", "beta_secret"]
            ]
            assert a["conversation_id"] != b["conversation_id"]
            path = base + "/" + a["conversation_id"] + "/messages"
            assert r.route(path, dict(text="STOP"), "") == {"messages": []}
            assert r.route(path, dict(text="cancel"), "") == {"messages": []}
            assert not r.route(base, dict(awb="A1", tms_api_key="alpha_secret"), "")[
                "messages"
            ]
            assert m.call_args.args[0] == "alpha_secret"
            assert not r.route("/list", {}, "admin")
            assert "alpha_secret" not in str(storage.query("select body from chats"))

    def test_http(self):
        data = json.dumps({"text": "private 9876543210"}).encode()
        statuses = []
        for _ in range(241):
            env = {
                "PATH_INFO": "/list",
                "REQUEST_METHOD": "POST",
                "CONTENT_TYPE": "application/json",
                "CONTENT_LENGTH": str(len(data)),
                "wsgi.input": io.BytesIO(data),
                "REMOTE_ADDR": "test",
            }
            out = server.application(env, lambda status, h: statuses.append(status))
            assert b"9876543210" not in out[0]
        assert statuses[0].startswith("403") and statuses[-1].startswith("429")

    def test_visitors(self):
        with patch.dict(os.environ, {"PUBLIC_DEMO": "1", "TMS_KEY": ""}):
            a, b = [r.route("/list", {}, "demo", x * 48) for x in "ab"]
            assert len(a) == len(b) == 5 and a[0]["id"] != b[0]["id"]
            with self.assertRaises(StopIteration):
                r.route("/detail", a[0], "demo", "b" * 48)
            with self.assertRaises(PermissionError):
                r.route("/list", {}, "demo")
            assert r.route("/chat", a[0], "")[0][1] == "Rescue"

    def test_rehearsal(self):
        c = self.fresh()
        r.turn(c, "tomorrow morning")
        r.turn(c, "evening instead")
        assert c["proposal"][1]["slot"] == "evening"
        assert c["proposal"][1]["date"] == "2026-12-24"
        with patch.object(r, "api", side_effect=TimeoutError()):
            r.turn(c, "yes")
        c["events"][-1][0] -= 121
        with patch.object(
            r,
            "api",
            side_effect=[
                {},
                dict(
                    status="REATTEMPT_SCHEDULED",
                    next_attempt=dict(date="2026-12-24", slot="evening"),
                ),
            ],
        ):
            r.tick(c)
        assert r.load(c["id"])["state"] == "Resolved"

    def test_sunday(self):
        with patch.object(r, "today", return_value=date(2026, 12, 26)):
            c = self.fresh()
            r.turn(c, "tomorrow morning")
            assert "proposal" not in c
            r.turn(c, "day after tomorrow evening")
            assert c["proposal"][1]["date"] == "2026-12-28"

    def test_log_privacy(self):
        import contextlib

        out = io.StringIO()
        with contextlib.redirect_stderr(out), contextlib.redirect_stdout(out):
            c = self.fresh()
            with patch.object(r, "api", return_value=dict(serviceable=True)) as api:
                r.turn(c, "Flat 1, Private Street, near ABC, PIN 110016")
                assert api.call_args.args == ("desk", "pincodes/110016")
            r.turn(c, "9876543210")
            assert "Private Street" not in str(r.route("/list", {}, "admin"))
        assert not out.getvalue()

    def test_remote_suppression(self):
        c = self.fresh()
        with patch.object(r, "api", return_value={"data": [dict(row, opted_out=True)]}):
            r.sync([c], "open", 1)
        assert r.load(c["id"])["state"] == "Stopped"
        assert r.turn(c, "yes") == []

    def test_worker_health(self):
        for value, expected in [(0, False), (r.time.monotonic(), True)]:
            with patch.object(r, "worker_check", value):
                body = server.application(
                    dict(PATH_INFO="/health", REQUEST_METHOD="GET"), lambda *args: None
                )
                assert json.loads(body[0])["worker"] == expected

    def test_contact_suppression(self):
        record = dict(row, customer={"phone": "+91 98765 43210"})
        first = r.start(record, "company")
        sibling = r.start(dict(record, awb="A2"), "company")
        with patch.object(
            r, "api", side_effect=[{}, dict(status="NDR", opted_out=True)]
        ) as m:
            assert r.turn(first, "STOP") == []
            muted = r.load(sibling["id"])
            assert muted["state"] == "Stopped"
            muted["events"][-1][0] -= 400
            r.tick(muted)
            assert m.call_count == 2
        record.update(awb="A3", customer={"phone": "9876543210"})
        third = r.start(record, "company")
        assert third["state"] == "Stopped" and not any(
            e[1] == "Rescue" for e in third["events"]
        )
        assert r.start(record, "another")["state"] == "Waiting"
        assert "9876543210" not in str(storage.query("select * from suppression"))

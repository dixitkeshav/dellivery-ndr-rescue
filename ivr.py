"""Exotel Gather / Passthru. No phone or query-string logging."""

import json
import os
import secrets
import time
from urllib.parse import parse_qs
import rescue as r
import storage


def accept(fields):
    if os.getenv("VOICE_TRIAL") != "1" or os.getenv("SANDBOX_FEED") == "1":
        raise PermissionError
    grant = json.loads(os.environ["VOICE_GRANT"])
    cid = grant["case"]
    sid = fields["callsid"]
    if (
        not sid
        or not grant.get("callback")
        or len(grant["callback"]) < 32
        or not secrets.compare_digest(grant["callback"], fields["proof"])
    ):
        raise PermissionError
    digit = fields.get("digits", fields.get("digitspressed", "")).strip('"')
    with r.ws.keyed(cid):
        c = r.load(cid)
        if (
            c["scope"] != "desk"
            or c["key"] != os.getenv("TMS_KEY")
            or c["key"] in ("demo", "")
            or grant.get("consent") is not True
            or storage.contact_id(c["key"], grant["phone"]) != c.get("contact")
            or not secrets.compare_digest(c.get("voice_sid", ""), storage.digest(sid))
            or time.time() >= min(grant["expires"], c["voice_attempt"] + 300)
        ):
            raise PermissionError
        if c.get("voice_choice"):
            return c["voice_choice"] == digit
        if digit not in ("1", "2", "9") or c["state"] == "Stopped":
            return False
        if digit != "9" and (
            c["state"] != "Human"
            or storage.blocked(c.get("contact"))
            or c.get("voice_event_count") != len(c["events"])
        ):
            return False
        c["voice_choice"] = digit
        if digit == "9":
            # Suppress immediately. The existing durable opt-out job reconciles TMS.
            r.suppress(c["contact"])
            c.update(state="Stopped", proposal=["opt-out", {}])
            r.event(c, "Voice", "Stop requested • contact suppressed")
            r.save(c)
        elif digit == "2":
            r.event(c, "Voice", "Customer requested a person")
            r.save(c)
        else:
            day = next(
                r.today() + r.timedelta(days=i)
                for i in (1, 2, 3)
                if r.valid(r.today() + r.timedelta(days=i))
            )
            r.event(c, "Voice", "Morning requested • confirmation required")
            c["state"] = "Waiting"
            r.turn(c, f"{day} morning")
        return True


def application(e, start):
    status = "403 Forbidden"
    try:
        if e["REQUEST_METHOD"] != "GET" or e["PATH_INFO"] != "/voice/response":
            raise PermissionError
        query = e["QUERY_STRING"]
        if len(query) > 8192:
            raise ValueError
        fields = {}
        for key, values in parse_qs(query, max_num_fields=100).items():
            name = key.lower()
            if len(values) != 1 or name in fields:
                raise ValueError
            fields[name] = values[0]
        if accept(fields):
            status = "200 OK"
    except (PermissionError, ValueError, KeyError, TypeError, AttributeError):
        pass
    except Exception:
        status = "503 Service Unavailable"
    start(status, [("Content-Type", "text/plain"), ("Cache-Control", "no-store")])
    return [b"OK" if status == "200 OK" else b"Unavailable"]

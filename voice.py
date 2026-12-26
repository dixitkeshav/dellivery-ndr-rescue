"""Exotel authentication and single-use voice trial."""

import base64
import json
import os
import re
from urllib import request, error


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def verify(open_url=None):
    config = os.getenv("EXOTEL_CONFIG")
    if not config:
        return "disabled"
    try:
        settings = json.loads(config)
        host, sid = settings["host"], settings["sid"]
        if host not in ("api.exotel.com", "api.in.exotel.com") or not re.fullmatch(
            r"[a-zA-Z0-9_-]+", sid
        ):
            return "invalid configuration"
        pair = settings["key"] + ":" + settings["token"]
        auth = base64.b64encode(pair.encode()).decode()
        req = request.Request(
            f"https://{host}/v1/Accounts/{sid}/Calls.json?PageSize=1",
            headers={"Authorization": "Basic " + auth, "Accept": "application/json"},
        )
        fetch = open_url or request.build_opener(NoRedirect()).open
        with fetch(req, timeout=10) as response:
            if (
                response.status == 200
                and response.headers.get_content_type() == "application/json"
            ):
                return "authenticated"
            return "unexpected response"
    except error.HTTPError as exc:
        return f"HTTP {exc.code}"
    except (ValueError, KeyError, TypeError):
        return "invalid configuration"
    except OSError:
        return "unreachable"


def startup():
    print("Exotel read-only check", verify(), flush=True)


def trial_request(c, now):
    """One short-lived, operator-provisioned trial grant for an exact desk case."""
    from urllib.parse import urlencode
    import storage

    if (
        os.getenv("VOICE_TRIAL") != "1"
        or os.getenv("SANDBOX_FEED") == "1"
        or c.get("scope") != "desk"
        or c.get("key") in ("demo", "", None)
        or c["key"] != os.getenv("TMS_KEY")
        or c["state"] != "Waiting"
        or not c.get("reminded")
        or c.get("voice_attempt")
        or any(e[1] == "Customer" for e in c["events"])
    ):
        return None
    try:
        grant = json.loads(os.environ["VOICE_GRANT"])
        config = json.loads(os.environ["EXOTEL_CONFIG"])
        phone = grant["phone"]
        caller = grant["caller"]
        flow = grant["flow"]
        sid = config["sid"]
        host = config["host"]
        if (
            grant["consent"] is not True
            or not re.fullmatch(r"[A-Za-z0-9_-]{32,100}", grant.get("callback", ""))
            or grant["case"] != c["id"]
            or grant["language"] != c["lang"]
            or not now < int(grant["expires"]) <= now + 86400
            or not re.fullmatch(r"[+]91[6-9][0-9]{9}", phone)
            or not re.fullmatch(r"[+]?[0-9]{10,15}", caller)
            or not re.fullmatch("[0-9]+", flow)
            or host not in ("api.exotel.com", "api.in.exotel.com")
            or not re.fullmatch("[a-zA-Z0-9_-]+", sid)
            or storage.contact_id(c["key"], phone) != c.get("contact")
            or storage.blocked(c["contact"])
        ):
            return None
        pair = config["key"] + ":" + config["token"]
        auth = base64.b64encode(pair.encode()).decode()
        payload = urlencode(
            dict(
                From=phone,
                CallerId=caller,
                Url=f"http://my.exotel.com/{sid}/exoml/start_voice/{flow}",
                Record="false",
            )
        ).encode()
        return request.Request(
            f"https://{host}/v1/Accounts/{sid}/Calls/connect.json",
            data=payload,
            headers={
                "Authorization": "Basic " + auth,
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
    except (ValueError, KeyError, TypeError):
        return None


def dispatch(req):
    """A lost response is ambiguous. Never automatically redial."""
    try:
        with request.build_opener(NoRedirect()).open(req, timeout=8) as response:
            data = json.load(response)
            if response.status in (200, 201) and data.get("Call", {}).get("Sid"):
                return str(data["Call"]["Sid"])
    except (ValueError, OSError, AttributeError, TypeError):
        pass
    return None

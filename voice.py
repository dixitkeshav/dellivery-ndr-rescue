"""Check Exotel access without dialing, following redirects or storing call records."""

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

"""Fail closed for private deployments. Only the challenge demo may run temporarily."""

from datetime import datetime
from urllib.parse import urlsplit
import time

EXPIRES = datetime.fromisoformat("2027-01-22T07:38:43.832873+00:00").timestamp()
SOURCE = "dpg-dclnl0s0916s739t3big-a"


def eligible(env, now):
    host = urlsplit(env.get("DATABASE_URL", "")).hostname or ""
    return (
        now >= EXPIRES
        and env.get("RENDER_SERVICE_ID") == "srv-dclnla40916s739t48og"
        and env.get("ENABLE_EVAL") == env.get("PUBLIC_DEMO") == "1"
        and env.get("SANDBOX_FEED") == "1"
        and env.get("VOICE_TRIAL") != "1"
        and not env.get("TMS_KEY")
        and not env.get("WEBHOOK_TOKEN")
        and not env.get("BRAND_TOKENS", "").strip("{} ")
        and bool(env.get("DATA_KEY"))
        and (host.split(".")[0] == SOURCE or not env.get("DATABASE_URL"))
    )


def prepare(env):
    if not eligible(env, time.time()):
        return False
    if env.get("DATABASE_URL"):
        import psycopg2

        try:
            db = psycopg2.connect(env["DATABASE_URL"], connect_timeout=5)
            try:
                db.cursor().execute("select 1")
            finally:
                db.close()
            return False
        except psycopg2.OperationalError:
            pass
    env.pop("DATABASE_URL", None)
    env["DB"] = ":memory:"
    env["SANDBOX_FEED"] = "0"
    env["VOICE_TRIAL"] = "0"
    env.pop("EXOTEL_CONFIG", None)
    env.pop("NEON_DATABASE_URL", None)
    env.pop("OPS_TOKEN", None)
    return True

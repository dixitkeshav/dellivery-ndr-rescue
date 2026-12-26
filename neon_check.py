"""Staged Neon connectivity probe. Never reads or copies app data."""

import os
import time
from statistics import median
from urllib.parse import urlsplit


def check(target):
    import psycopg2

    if not (urlsplit(target).hostname or "").endswith(".neon.tech"):
        raise ValueError("invalid destination")
    timings = []
    db = psycopg2.connect(
        target,
        connect_timeout=12,
        sslmode="verify-full",
        sslrootcert="/etc/ssl/certs/ca-certificates.crt",
    )
    try:
        with db:
            cur = db.cursor()
            for _ in range(5):
                start = time.monotonic()
                cur.execute("SELECT 1")
                if cur.fetchone() != (1,):
                    raise ValueError("unexpected response")
                timings.append(time.monotonic() - start)
        return round(median(timings) * 1000)
    finally:
        db.close()


def startup():
    target = os.getenv("NEON_DATABASE_URL")
    if target and ".neon.tech" not in os.getenv("DATABASE_URL", ""):
        try:
            print("Neon verified median SQL ms", check(target), flush=True)
        except Exception as exc:
            print("Neon probe failed", type(exc).__name__, flush=True)

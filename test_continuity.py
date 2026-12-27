import unittest
from unittest.mock import patch
import psycopg2
import continuity as c

demo = dict(
    RENDER_SERVICE_ID="srv-dclnla40916s739t48og",
    DATABASE_URL="postgres://" + c.SOURCE + "/test",
    DATA_KEY="x" * 32,
    PUBLIC_DEMO="1",
    ENABLE_EVAL="1",
    SANDBOX_FEED="1",
    NEON_DATABASE_URL="unused",
    EXOTEL_CONFIG="unused",
    OPS_TOKEN="admin",
)


class Continuity(unittest.TestCase):
    def test_only_expired_demo(self):
        self.assertFalse(c.eligible(demo, c.EXPIRES - 1))
        for change in [
            dict(ENABLE_EVAL="0"),
            dict(TMS_KEY="private"),
            dict(VOICE_TRIAL="1"),
            dict(DATABASE_URL="postgres://other/db"),
            dict(RENDER_SERVICE_ID="other"),
            dict(PUBLIC_DEMO="0"),
            dict(WEBHOOK_TOKEN="private"),
        ]:
            self.assertFalse(c.eligible(dict(demo, **change), c.EXPIRES + 1))

    def test_healthy_database_wins(self):
        env = demo.copy()
        with (
            patch.object(c.time, "time", return_value=c.EXPIRES + 1),
            patch.object(psycopg2, "connect"),
        ):
            self.assertFalse(c.prepare(env))
        self.assertEqual(env, demo)

    def test_suspension(self):
        env = demo.copy()
        with (
            patch.object(c.time, "time", return_value=c.EXPIRES + 1),
            patch.object(psycopg2, "connect", side_effect=psycopg2.OperationalError()),
        ):
            self.assertTrue(c.prepare(env))
        self.assertEqual(env["DB"], ":memory:")
        self.assertEqual(env["SANDBOX_FEED"], "0")
        self.assertTrue(
            set(env).isdisjoint(
                {"DATABASE_URL", "NEON_DATABASE_URL", "EXOTEL_CONFIG", "OPS_TOKEN"}
            )
        )

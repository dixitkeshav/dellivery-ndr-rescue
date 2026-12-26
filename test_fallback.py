import os
import unittest
from unittest.mock import patch, MagicMock

os.environ["DB"] = ":memory:"
os.environ.pop("DATABASE_URL", None)
import storage as s


class Fallback(unittest.TestCase):
    def test_deadlines(self):
        c = dict(state="Pending", events=[[100, "Review", "Unverified"]])
        for i, expected in enumerate([221, 400, 1000, 3700, None]):
            c["rechecks"] = i
            self.assertEqual(s.due(c), expected)

    def test_no_idle_sql_and_new_job(self):
        with (
            patch.object(s, "next_job", 0),
            patch.object(s, "query", side_effect=[[], [(None,)]]) as read,
        ):
            self.assertEqual(s.ready_jobs(1), [])
            self.assertEqual(s.ready_jobs(2), [])
            self.assertEqual(read.call_count, 2)
            with patch.object(s, "db", MagicMock()):
                s.save(
                    dict(
                        id="x",
                        scope="desk",
                        key="test",
                        awb="A1",
                        state="Pending",
                        events=[[5, "Review", "pending"]],
                    )
                )
            self.assertEqual(s.next_job, 126)

    def test_resume_idle(self):
        old = MagicMock(closed=False)
        driver = MagicMock()
        with (
            patch.object(s, "db", old),
            patch.object(s, "url", "postgres://test"),
            patch.object(s, "last_use", -500),
            patch.object(s, "psycopg2", driver, create=True),
        ):
            with s.transaction():
                self.assertIs(s.db, driver.connect.return_value)
            old.close.assert_called_once()

    def test_neon_resume(self):
        import rescue as r

        with (
            patch.dict(os.environ, TMS_KEY="fixture"),
            patch.object(s, "url", "postgres://example.neon.tech/db"),
            patch.object(s, "setting", return_value=["open", 4]),
            patch.object(s, "configure") as write,
            patch.object(r, "sync", side_effect=[5, None, None]) as sync,
            patch.object(r.time, "sleep", side_effect=StopIteration) as wait,
            self.assertRaises(StopIteration),
        ):
            r.poller()
        self.assertEqual(
            [x.args[1:] for x in sync.call_args_list],
            [("open", 4), ("open", 5), ("closed", 1)],
        )
        write.assert_called_with("poll-position", ["open", 1])
        wait.assert_called_once_with(1800)

    def test_outage_resume(self):
        import rescue as r

        c = dict(state="Pending", events=[[100, "Review", "unverified"]], rechecks=2)
        with (
            patch.object(r, "apply_suppression"),
            patch.object(r, "save"),
            patch.object(r, "execute", return_value=None) as write,
            patch.object(r.time, "time", return_value=999) as clock,
        ):
            r.tick(c)
            write.assert_not_called()
            clock.return_value = 1000
            r.tick(c)
            write.assert_called_once_with(c)
            self.assertEqual(c["rechecks"], 3)

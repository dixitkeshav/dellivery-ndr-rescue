import unittest
from unittest.mock import patch, call
import neon_check as n


class Neon(unittest.TestCase):
    def test_probe(self):
        with patch("psycopg2.connect") as connect:
            db = connect.return_value
            cur = db.cursor.return_value
            cur.fetchone.return_value = (1,)
            n.check("postgresql://test.neon.tech/db")
            self.assertEqual(cur.execute.call_args_list, [call("SELECT 1")] * 5)
            db.close.assert_called_once()
            self.assertEqual(connect.call_args.kwargs["sslmode"], "verify-full")

    def test_invalid_target(self):
        with self.assertRaises(ValueError):
            n.check("postgresql://example.com/example")

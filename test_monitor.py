from io import BytesIO
from unittest import TestCase
from unittest.mock import Mock
from urllib.error import HTTPError
from check_service import check


class Service(TestCase):
    def test_cold_start(self):
        fetch = Mock(
            side_effect=[
                BytesIO(b"<html>Starting</html>"),
                TimeoutError(),
                BytesIO(b'{"ok":true,"worker":true}'),
                HTTPError("test", 400, "bad", {}, None),
            ]
        )
        check(fetch, lambda _: None)
        self.assertEqual(fetch.call_count, 4)
        self.assertEqual(fetch.call_args.args[0].get_method(), "POST")

    def test_evaluator_missing_or_open(self):
        for response in (HTTPError("test", 404, "missing", {}, None), BytesIO(b"{}")):
            with self.assertRaises(RuntimeError):
                check(
                    Mock(side_effect=[BytesIO(b'{"ok":true,"worker":true}'), response]),
                    lambda _: None,
                )

    def test_worker_down(self):
        with self.assertRaises(RuntimeError):
            check(
                Mock(
                    side_effect=lambda *a, **kw: BytesIO(b'{"ok":true,"worker":false}')
                ),
                lambda _: None,
            )

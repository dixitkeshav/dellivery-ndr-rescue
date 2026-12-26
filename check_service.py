"""Public checks with no valid API key, customer records or write requests."""

import json
import time
from urllib import error, request

ORIGIN = "https://dellivery-rescue-ops-jajj.onrender.com"


def check(fetch=request.urlopen, pause=time.sleep):
    deadline = time.monotonic() + 240
    for delay in (0, 10, 20, 30):
        if time.monotonic() + delay >= deadline:
            break
        pause(delay)
        try:
            with fetch(
                ORIGIN + "/health", timeout=min(80, max(1, deadline - time.monotonic()))
            ) as response:
                status = json.loads(response.read(1024))
                if (
                    not isinstance(status, dict)
                    or status.get("ok") is not True
                    or status.get("worker") is not True
                ):
                    continue
            probe = request.Request(
                ORIGIN + "/api/eval/conversations",
                b'{"awb":"DUMMY","tms_api_key":""}',
                {"Content-Type": "application/json"},
            )
            try:
                with fetch(probe, timeout=15):
                    raise RuntimeError("Evaluator accepted empty credentials")
            except error.HTTPError as exc:
                if exc.code == 400:
                    return
                if exc.code < 500 and exc.code != 429:
                    raise RuntimeError(
                        f"Unexpected evaluator status {exc.code}"
                    ) from exc
        except (OSError, ValueError):
            continue
    raise RuntimeError("Worker or evaluator unavailable after retries")


if __name__ == "__main__":
    check()
    print("Worker ready and evaluator rejected empty credentials")

import json, os, time, threading, logging
from collections import deque, defaultdict
from pathlib import Path
from waitress import serve
import rescue as r

logging.disable(logging.CRITICAL)
limits = defaultdict(deque)
gate = threading.Lock()
html = Path("index.html").read_bytes()


def application(e, start):
    def send(status, body=b"{}", mime="application/json"):
        start(
            status,
            [
                ("Content-Type", mime),
                ("Cache-Control", "no-store"),
                ("Referrer-Policy", "no-referrer"),
                ("X-Frame-Options", "DENY"),
                ("X-Content-Type-Options", "nosniff"),
                (
                    "Content-Security-Policy",
                    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
                ),
            ],
        )
        return [body]

    path = e["PATH_INFO"]
    if e["REQUEST_METHOD"] in ("GET", "HEAD"):
        if path == "/health":
            ready = r.worker_check > 0 and time.monotonic() - r.worker_check < 180
            return send(
                "200 OK" if ready else "503 Service Unavailable",
                json.dumps(dict(ok=ready, worker=ready)).encode(),
            )
        return (
            send("200 OK", html, "text/html; charset=utf-8")
            if path == "/"
            else send("404 Not Found")
        )
    if e["REQUEST_METHOD"] != "POST":
        return send("405 Method Not Allowed")
    try:
        if e.get("CONTENT_TYPE", "").split(";")[0] != "application/json":
            raise ValueError
        n = int(e.get("CONTENT_LENGTH") or 0)
        if not 0 < n <= 8192:
            raise ValueError
        with gate:
            now = time.monotonic()
            ip = e.get("REMOTE_ADDR", "")
            q = limits[ip]
            while q and q[0] < now - 60:
                q.popleft()
            if len(q) >= 240:
                return send("429 Too Many Requests")
            q.append(now)
        b = json.loads(e["wsgi.input"].read(n))
        if not isinstance(b, dict) or any(not isinstance(v, str) for v in b.values()):
            raise ValueError
        with r.lock:
            result = r.route(
                path,
                b,
                e.get(
                    "HTTP_X_WEBHOOK_TOKEN" if path == "/webhook" else "HTTP_X_OPS", ""
                ),
                e.get("HTTP_X_VISITOR", ""),
            )
        return send("200 OK", json.dumps(result).encode())
    except PermissionError:
        return send("403 Forbidden")
    except (KeyError, StopIteration):
        return send("404 Not Found")
    except (ValueError, TypeError):
        return send("400 Bad Request")
    except Exception:
        return send("503 Service Unavailable")


def run():
    r.bootstrap()
    threading.Thread(target=r.worker, daemon=True).start()
    serve(
        application,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8040")),
        threads=8,
        max_request_body_size=8192,
        clear_untrusted_proxy_headers=True,
    )


if __name__ == "__main__":
    run()

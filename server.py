import json, os, time, threading, logging
import continuity

# Select storage before workspace imports the database module.
temporary = __name__ == "__main__" and continuity.prepare(os.environ)
import workspace
import voice
import neon_check
from pathlib import Path
from waitress import serve
import rescue as r

logging.disable(logging.CRITICAL)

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
    if path == "/voice/response":
        from ivr import application as respond

        return respond(e, start)
    if e["REQUEST_METHOD"] in ("GET", "HEAD"):
        if path == "/health":
            ready = r.worker_check > 0 and time.monotonic() - r.worker_check < 180
            return send(
                "200 OK" if ready else "503 Service Unavailable",
                json.dumps(dict(ok=ready, worker=ready, temporary=temporary)).encode(),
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
        b = json.loads(e["wsgi.input"].read(n))
        if not isinstance(b, dict) or any(not isinstance(v, str) for v in b.values()):
            raise ValueError
        if not workspace.limit(path, b, e):
            return send("429 Too Many Requests")
        with workspace.serialized(path, b, e.get("HTTP_X_VISITOR", "")):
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
    if temporary:
        print("Temporary demo and evaluation sessions only", flush=True)
    r.bootstrap()
    threading.Thread(target=neon_check.startup, daemon=True).start()
    if os.getenv("EXOTEL_CONFIG"):
        threading.Thread(target=voice.startup, daemon=True).start()
    threading.Thread(target=r.poller, daemon=True).start()
    threading.Thread(target=r.worker, daemon=True).start()
    serve(
        application,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8040")),
        threads=24,
        max_request_body_size=8192,
        clear_untrusted_proxy_headers=True,
    )


if __name__ == "__main__":
    run()

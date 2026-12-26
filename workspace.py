"""Access-scoped settings and read-only evidence. No raw messages in public summaries."""

import re, hashlib, threading, os, json
from collections import defaultdict, deque
from time import monotonic
from storage import configure, setting, load
from contextlib import contextmanager

# Bounded lock pool. Each operation holds at most one business lock.
locks = [threading.RLock() for _ in range(1021)]


def keyed(value):
    return locks[
        int.from_bytes(hashlib.sha256(value.encode()).digest()[:4], "big") % len(locks)
    ]


def resource(path, b, visitor):
    if path == "/api/eval/conversations":
        return "new:" + b.get("tms_api_key", "") + "|" + b.get("awb", "")
    if path.endswith("/messages"):
        return path.split("/")[-2]
    if path == "/list":
        return "visitor:" + visitor
    if path == "/webhook":
        return "ingest:" + b.get("awb", "")
    return b.get("id") or path


@contextmanager
def serialized(path, b, visitor):
    with keyed(resource(path, b, visitor)):
        yield


def mask(text):
    text = re.sub(
        r"(?<!\d)(?:\+?91[ .-]?)?(?:\(?\d\)?[ .-]?){9,14}(?!\d)",
        "[phone hidden] ",
        text,
    )
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", "[email hidden]", text)
    return text.strip()


def visible(events):
    return [[t, k, mask(v)] for t, k, v in events]


def evidence(cid):
    c = load(cid)
    if c["scope"] != "eval":
        raise KeyError
    return {
        "state": c["state"],
        "language": c["lang"],
        "outcome": c.get("action"),
        "events": [
            [t, k, v if k in ("Intent", "Verified", "Attempt", "TMS") else ""]
            for t, k, v in c["events"]
        ],
    }


def brand_key(key, visitor, brand):
    return "brand|" + key + "|" + visitor + "|" + brand


labels = {
    "Reattempt": "reattempt",
    "Address correction": "address",
    "Prepaid": "payment-mode",
    "Return to origin": "rto",
}
languages = {"English": "en", "Hindi": "hi", "Tamil": "ta", "Hinglish": "hinglish"}
greetings = {"Friendly": "Welcome", "Formal": "Delivery support", "Concise": "Delivery"}


def update_brand(key, visitor, b):
    data = json.loads(b["settings"])
    if (
        not isinstance(data, dict)
        or data.get("tone") not in greetings
        or data.get("lang") not in languages
        or not isinstance(data.get("actions"), list)
        or any(v not in labels for v in data["actions"])
    ):
        raise ValueError
    if not re.fullmatch(
        r"(?:[01]\d|2[0-3]):[0-5]\d\s*[–-]\s*(?:[01]\d|2[0-3]):[0-5]\d",
        data.get("hours", ""),
    ):
        raise ValueError
    settings = {k: data[k] for k in ("tone", "lang", "actions", "hours")}
    configure(brand_key(key, visitor, b["brand"]), settings)
    return settings


def effective(c):
    base = json.loads(os.getenv("BRAND_RULES", "{}")).get(c["brand"], {})
    if c.get("scope") != "desk":
        return base
    model = setting(brand_key(c["key"], c.get("visitor", ""), c["brand"]))
    if not model:
        return base
    allowed = [
        labels[v]
        for v in model["actions"]
        if labels[v] in base.get("actions", labels.values())
    ]
    return dict(
        base,
        actions=allowed,
        default=languages[model["lang"]],
        greeting=c["brand"] + " · " + greetings[model["tone"]],
    )


gate = threading.Lock()
buckets = defaultdict(deque)


def limit(path, b, e):
    if path.startswith("/api/eval/"):
        scope = "eval:" + (b.get("tms_api_key") or path)
    elif path == "/chat":
        scope = "chat:" + b.get("id", "")
    else:
        scope = "desk:" + (
            e.get("HTTP_X_VISITOR") or e.get("HTTP_X_OPS") or e.get("REMOTE_ADDR", "")
        )
    now = monotonic()
    with gate:
        if len(buckets) > 8192:
            for key in [key for key, v in buckets.items() if not v or v[-1] < now - 60]:
                del buckets[key]
            if len(buckets) > 16384:
                return False
        q = buckets[hashlib.sha256(scope.encode()).digest()]
        while q and q[0] < now - 60:
            q.popleft()
        if len(q) >= 240:
            return False
        q.append(now)
        return True

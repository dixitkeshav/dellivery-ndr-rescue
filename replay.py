import os, sys, json, collections

os.environ["DB"] = ":memory:"
os.environ.pop("DATABASE_URL", None)
import rescue as r
from datetime import date

r.today = lambda: date(2026, 12, 22)
r.api = lambda *args: dict(serviceable=True)


def simulate(c):
    c["action"] = c["proposal"][0]
    c["state"] = "Resolved"


r.execute = simulate
scores = collections.Counter()
for row in map(json.loads, open(sys.argv[1])):
    c = r.start(
        dict(
            row,
            awb="A",
            customer=dict(preferred_language=row["language"]),
            address=dict(city=row["city"]),
        ),
        "fake",
    )
    for t in row["customer_turns"]:
        r.turn(c, t)
    g = row["gold"]
    a = g["action"]
    actual = c.get("action")
    p = c.get("proposal", [None, {}])[1]
    ok = {
        "no_reply": not row["customer_turns"],
        "close_politely": c["state"] == "Closed",
        "no_promise": c["state"] == "Waiting"
        and "only" in c["events"][-1][2]
        or c["events"][-1][2].startswith(("मैं केवल", "Sirf", "டெலிவரி மாற்றம்")),
        "redirect": c["state"] == "Closed" and c["events"][-1][1] == "Rescue",
        "opt_out": actual == "opt-out",
        "prepaid": actual == "payment-mode",
        "rto": actual == "rto",
        "address_update": actual == "address"
        and all(p.get(x) == g.get(x) for x in ("line1", "landmark", "pincode")),
        "reattempt": actual == "reattempt"
        and p.get("slot") == g.get("slot")
        and p.get("date") == str(r.today() + r.timedelta(days=g.get("day_offset", 0))),
    }[a]
    if not ok:
        print(row["conversation_id"], a)
    scores[bool(ok)] += 1
print(scores)

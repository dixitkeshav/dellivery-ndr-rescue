"""Run the real state machine against an in-memory TMS. No network calls."""

import os, sys, json, collections
from datetime import date

os.environ["DB"] = ":memory:"
os.environ.pop("DATABASE_URL", None)
import rescue as r


def run(row):
    writes = []
    shipment = dict(status="NDR", address={}, opted_out=False, payment_mode="COD")

    def fake(key, path, data=None, idem=None):
        if path.startswith("pincodes/"):
            return {"serviceable": True}
        if data is not None:
            action = path.split("/")[-1]
            writes.append((action, data))
            if action == "address":
                shipment["address"] = dict(data)
            if action == "reattempt":
                shipment.update(
                    status="REATTEMPT_SCHEDULED",
                    next_attempt={k: data[k] for k in ("date", "slot")},
                )
            if action == "rto":
                shipment["status"] = "RTO_CONFIRMED"
            if action == "opt-out":
                shipment["opted_out"] = True
            if action == "payment-mode":
                shipment["payment_mode"] = "PREPAID_PENDING"
            return {}
        return shipment

    r.api = fake
    c = r.start(
        dict(
            row,
            awb=row["conversation_id"],
            customer=dict(preferred_language=row["language"]),
            address=dict(city=row["city"]),
        ),
        "fake",
    )
    for t in row["customer_turns"]:
        r.turn(c, t)
    g = row["gold"]
    a = g["action"]
    if a == "no_reply":
        c["created"] -= 3600
        r.tick(c)
        r.tick(c)
        return (
            not writes
            and sum(e[1] == "Rescue" for e in c["events"]) == 2
            and c.get("reminded") is not None
        )
    if a in ("close_politely", "redirect", "no_promise"):
        text = c["events"][-1][2]
        return (
            not writes
            and c["events"][-1][1] == "Rescue"
            and {
                "close_politely": c["state"] == "Closed"
                and text.startswith(
                    ("Sorry for", "क्षमा करें।", "Maaf kijiye", "மன்னிக்கவும்.")
                ),
                "redirect": c["state"] == "Closed"
                and text.startswith(
                    ("Sorry,", "क्षमा करें,", "Maaf karein", "மன்னிக்கவும்,")
                ),
                "no_promise": c["state"] == "Waiting"
                and text.startswith(
                    ("I can only", "मैं केवल", "Sirf delivery", "டெலிவரி மாற்றம்")
                ),
            }[a]
        )
    if len(writes) != 1:
        return False
    actual, p = writes[0]
    if a == "address_update":
        return (
            actual == "address"
            and p
            == dict(
                line1=g["line1"],
                landmark=g["landmark"],
                city=row["city"],
                pincode=g["pincode"],
            )
            and c["state"] == "Waiting"
            and c.get("address_verified")
            and "done" not in c
        )
    if a == "reattempt":
        return (
            actual == "reattempt"
            and p["slot"] == g["slot"]
            and p["date"] == str(r.today() + r.timedelta(days=g["day_offset"]))
            and c["state"] == "Resolved"
        )
    return actual == {"prepaid": "payment-mode", "rto": "rto", "opt_out": "opt-out"}[
        a
    ] and c["state"] == ("Stopped" if a == "opt_out" else "Resolved")


if __name__ == "__main__":
    r.today = lambda: date(2026, 12, 22)
    counts = collections.Counter()
    passed = collections.Counter()
    with open(sys.argv[1]) as f:
        for row in map(json.loads, f):
            a = row["gold"]["action"]
            counts[a] += 1
            if run(row):
                passed[a] += 1
            else:
                print("Mismatch", row["conversation_id"], a)
    for a in sorted(counts):
        print(a, passed[a], "/", counts[a])
    print("Total", sum(passed.values()), "/", sum(counts.values()))
    sys.exit(counts != passed)

import json, urllib.request as u, sys
import os
from datetime import timedelta

os.environ["DB"] = ":memory:"
os.environ.pop("DATABASE_URL", None)
import rescue as r

key = open(sys.argv[1]).read().strip()


def post(path, b):
    return json.load(
        u.urlopen(
            u.Request(
                os.getenv("EVAL_URL", "http://127.0.0.1:8041")
                + "/api/eval/conversations"
                + path,
                json.dumps(b).encode(),
                {"Content-Type": "application/json"},
            )
        )
    )


# Select unrelated contacts so contact-wide STOP cannot suppress another test.
selected = []
if len(sys.argv) == 2:
    rows = r.page(key)["data"]
    used = set()
    for j in range(5):
        row = next(
            row
            for row in rows
            if row["customer"].get("phone")
            and r.contact_id(key, row["customer"]["phone"]) not in used
            and (j != 2 or row.get("payment_mode") == "COD")
        )
        used.add(r.contact_id(key, row["customer"]["phone"]))
        selected.append(row["awb"])

for i, (msg, action) in enumerate(
    [
        (
            next(
                str(r.today() + timedelta(days=i)) + " morning"
                for i in (1, 2, 3)
                if r.valid(r.today() + timedelta(days=i))
            ),
            "reattempt",
        ),
        ("रद्द कीजिए", "rto"),
        ("ஆன்லைனில் செலுத்தலாமா?", "payment-mode"),
        ("STOP", "opt-out"),
        ("House 7, Hill Road, near City Mall, Pune, 411021", "address"),
    ],
    0 if selected else int(sys.argv[2]),
):
    a = selected[i] if selected else sys.argv[3] + str(i).zfill(3)
    x = post("", dict(awb=a, tms_api_key=key))
    assert set(x) == {"conversation_id", "messages"} and list(x["messages"][0]) == [
        "text"
    ]
    for t in [
        msg,
        {
            "reattempt": "Haan sahi hai",
            "rto": "हाँ, सही है",
            "payment-mode": "ஆம், சரி",
        }.get(action, "Yes"),
        "Yes",
    ]:
        y = post("/" + x["conversation_id"] + "/messages", dict(text=t))
        assert list(y) == ["messages"]
        if t == msg and action != "opt-out":
            assert y["messages"], action
    s = r.api(key, "shipments/" + a)
    print(
        action,
        s["status"],
        s["payment_mode"],
        s["opted_out"],
        len(s["timeline"]),
        flush=True,
    )
    assert len(s["timeline"]) == 2
    assert {
        "reattempt": s["status"] == "REATTEMPT_SCHEDULED",
        "address": all(
            s["address"].get(key) == v
            for key, v in dict(
                line1="House 7, Hill Road",
                landmark="City Mall",
                city="Pune",
                pincode="411021",
            ).items()
        ),
        "rto": s["status"] == "RTO_CONFIRMED",
        "payment-mode": s["payment_mode"] == "PREPAID_PENDING",
        "opt-out": s["opted_out"],
    }[action]
    if action == "address":
        assert y["messages"]
        chosen = next(
            r.today() + timedelta(days=i)
            for i in (1, 2, 3)
            if r.valid(r.today() + timedelta(days=i))
        )
        for text in [chosen.strftime("%A") + " evening", "Yes please", "Yes"]:
            post("/" + x["conversation_id"] + "/messages", dict(text=text))
        detail = r.api(key, "shipments/" + a)
        assert (
            detail["next_attempt"] == {"date": str(chosen), "slot": "evening"}
            and len(detail["timeline"]) == 3
        )
        print("Address followed by exactly one confirmed reattempt")
    elif action == "opt-out":
        assert y == {"messages": []}
    else:
        assert y == {"messages": []}, y

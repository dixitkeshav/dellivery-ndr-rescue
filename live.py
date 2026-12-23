import json, urllib.request as u, sys
import os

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


for i, (msg, action) in enumerate(
    [
        ("kal subah", "reattempt"),
        ("रद्द कीजिए", "rto"),
        ("ஆன்லைனில் செலுத்தலாமா?", "payment-mode"),
        ("STOP", "opt-out"),
        ("Flat 302, Lane 3, near SBI ATM, pin 110016", "address"),
    ],
    int(sys.argv[2]),
):
    a = sys.argv[3] + str(i).zfill(3)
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
        "address": s["address"]["pincode"] == "110016",
        "rto": s["status"] == "RTO_CONFIRMED",
        "payment-mode": s["payment_mode"] == "PREPAID_PENDING",
        "opt-out": s["opted_out"],
    }[action]
    if action == "opt-out":
        assert y == {"messages": []}
    else:
        assert y == {"messages": []}, y

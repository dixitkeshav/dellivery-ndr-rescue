from typing import TypedDict, Literal, NotRequired


class Shipment(TypedDict):
    awb: str
    status: str
    address: dict
    opted_out: bool
    timeline: list[dict]
    next_attempt: dict | None
    payment_mode: str


class NDR(TypedDict):
    awb: str
    customer: dict
    address: dict
    brand: str
    reason_code: str
    ndr_id: NotRequired[str]


class Page(TypedDict):
    data: list[NDR]
    next_page: int | None


class Conversation(TypedDict):
    id: str
    awb: str
    key: str
    scope: str
    reason: str
    lang: str
    events: list
    state: Literal[
        "Waiting",
        "Confirming",
        "Human",
        "Pending",
        "Stopped",
        "Resolved",
        "Closed",
        "Failed",
    ]
    proposal: NotRequired[list]
    action: NotRequired[
        Literal["rto", "payment-mode", "opt-out", "reattempt", "address"]
    ]


class Client:
    def __init__(self, key: str, request):
        self.key = key
        self.request = request

    def page(self, status: Literal["open", "closed"], n: int = 1) -> Page:
        return self.request(self.key, f"ndr?status={status}&page={n}&per_page=50")

    def lookup(self, awb: str) -> NDR:
        return next(
            x
            for x in self.request(self.key, "ndr?awb=" + awb)["data"]
            if x["awb"] == awb
        )

    def shipment(self, awb: str) -> Shipment:
        return self.request(self.key, "shipments/" + awb)

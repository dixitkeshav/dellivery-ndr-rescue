"""Local extraction only. A parse never authorizes a shipment change."""

import calendar
import re
from datetime import date, timedelta
from collections import Counter
from math import sqrt

WEEK = [
    r"\b(?:mon(?:day)?|somvaar|somvar|somwar)\b|सोमवार|திங்கள்|திங்கட்",
    r"\b(?:tue(?:sday)?|mangalvar|mangalwar)\b|मंगलवार|செவ்வாய்",
    r"\b(?:wed(?:nesday)?|budhvar|budhwar)\b|बुधवार|புதன்",
    r"\b(?:thu(?:rsday)?|guruwar|guruvar)\b|गुरुवार|बृहस्पतिवार|வியாழ",
    r"\b(?:fri(?:day)?|shukravar|shukrawar)\b|शुक्रवार|வெள்ளி",
    r"\b(?:sat(?:urday)?|shanivar|shaniwar)\b|शनिवार|சனி",
    r"\b(?:sun(?:day)?|ravivar|raviwar)\b|रविवार|ஞாயிறு",
]
HINDI = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()
TAMIL = "ஜனவரி பிப்ரவரி மார்ச் ஏப்ரல் மே ஜூன் ஜூலை ஆகஸ்ட் செப்டம்பர் அக்டோபர் நவம்பர் டிசம்பர்".split()
MONTHS = {
    s.lower(): i
    for i in range(1, 13)
    for s in [
        calendar.month_name[i],
        calendar.month_abbr[i],
        HINDI[i - 1],
        TAMIL[i - 1],
    ]
}
MONTHS["दिसम्बर"] = 12
month = "|".join(sorted(MONTHS, key=len, reverse=True))
SLOTS = {
    "morning": r"\b(?:morning|subah|subha|savere)\b|सुबह|காலை",
    "afternoon": r"\b(?:afternoon|dopahar|dophar|noon)\b|दोपहर|மதியம்",
    "evening": r"\b(?:evening|shaam|sham)\b|शाम|மாலை",
}


def schedule(text, today):
    slots = [s for s, p in SLOTS.items() if re.search(p, text)]
    if len(slots) > 1:
        raise ValueError
    weekdays = [i for i, p in enumerate(WEEK) if re.search(p, text)]
    if len(weekdays) > 1:
        raise ValueError
    day = None
    iso = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    named = re.search(
        r"(?<!\d)(\d{1,2})(?:st|nd|rd|th)?\s+("
        + month
        + r")(?![a-z])(?:,?\s+(\d{4}))?",
        text,
    )
    reverse = re.search(
        r"(" + month + r")\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4}))?", text
    )
    if iso:
        day = date.fromisoformat(iso[0])
    elif named or reverse:
        m = named or reverse
        mo = MONTHS[m[2] if named else m[1]]
        day = date(
            int(m[3] or today.year + (mo < today.month)),
            mo,
            int(m[1] if named else m[2]),
        )
    elif re.search(r"day after tomorrow|\bparso[n]?\b|परसों|மறுநாள்", text):
        day = today + timedelta(days=2)
    elif re.search(r"\btomorrow\b|\bkal\b|कल|நாளை", text):
        day = today + timedelta(days=1)
    elif re.search(r"\btoday\b|\baaj\b|आज|இன்று", text):
        day = today
    elif weekdays:
        day = today + timedelta(days=(weekdays[0] - today.weekday()) % 7)
    if day and weekdays and day.weekday() != weekdays[0]:
        raise ValueError
    return day, slots[0] if slots else None


def friendly(day, lang):
    i = day.weekday()
    if lang == "hi":
        return (
            "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार".split()[i]
            + f", {day.day} "
            + HINDI[day.month - 1]
        )
    if lang == "ta":
        return (
            "திங்கள் செவ்வாய் புதன் வியாழன் வெள்ளி சனி ஞாயிறு".split()[i]
            + f", {day.day} "
            + TAMIL[day.month - 1]
        )
    return f"{calendar.day_name[i]}, {day.day} {calendar.month_name[day.month]}"


# Pilot city aliases and PIN prefixes help detect conflicts. Serviceability still
# comes from the TMS, and unknown places need an explicit city.
PREFIX = dict(
    zip(
        "110 400 411 560 600 641 226 500 800 700 302 380 122 201".split(),
        "Delhi Mumbai Pune Bengaluru Chennai Coimbatore Lucknow Hyderabad Patna Kolkata Jaipur Ahmedabad Gurugram Noida".split(),
    )
)
cities = set(PREFIX.values()) | {
    "New Delhi",
    "Bangalore",
    "Gurgaon",
    "Navi Mumbai",
    "Chandigarh",
    "Indore",
    "Surat",
    "Madurai",
    "Kochi",
}
cities_re = "|".join(sorted(cities, key=len, reverse=True))
aliases = {
    "bangalore": "bengaluru",
    "new delhi": "delhi",
    "gurgaon": "gurugram",
    "navi mumbai": "mumbai",
}


def canonical(s):
    return aliases.get(s.lower(), s.lower())


def address_turn(c, text):
    t = text.strip(" .।,")
    draft = c.setdefault("draft", {})
    pin = re.search(r"(?<!\d)\d{5,7}(?!\d)", t)
    if pin:
        draft["pincode"] = pin[0]
        t = (t[: pin.start()] + t[pin.end() :]).strip(" ,.-")
        t = re.sub(
            r"(?:pin(?:code)?|postal code|पिनकोड|பின்கோடு)\s*[:=-]?$", "", t, flags=re.I
        ).strip(" ,")
    t = re.sub(
        r"^(?:(?:the )?address (?:is wrong|galat hai)|house no is missing|ghar ka number missing tha|पता गलत है|முகவரி தவறு)[.।]?\s*",
        "",
        t,
        flags=re.I,
    )
    t = re.sub(
        r"^(?:it is|(?:my |full |new |correct )?address(?: is)?|deliver (?:it )?to|please deliver to|change (?:my )?address to)\s*[:=-]?\s*",
        "",
        t,
        flags=re.I,
    )
    t = t.strip(" ,.-")
    explicit = re.search(
        r"(?:^|[,;]\s*|\s+)(?:city|शहर|நகரம்)\s*[:=]\s*([^,;]+)", t, re.I
    )
    city = None
    if explicit:
        city = explicit[1].strip()
        t = (t[: explicit.start()] + "," + t[explicit.end() :]).strip(" ,")
    else:
        m = re.search(r"(?:^|[,;\s-]+)(" + cities_re + r")\s*$", t, re.I)
        if m and not re.search(r"(?:near|opposite|landmark)\s*$", t[: m.start()], re.I):
            city = m[1].title()
            t = t[: m.start()].strip(" ,")
        elif re.match(r"^city\s+", t, re.I) and not re.match(
            r"^city (?:mall|centre|center)", t, re.I
        ):
            city = t[5:].strip()
            t = ""
    if not city:
        part = re.search(r"(?:^|,\s*)(" + cities_re + r")(?=\s*,)", t, re.I)
        if part:
            city = part[1].title()
            t = (t[: part.start()] + t[part.end() :]).strip(" ,")
    if city:
        draft.update(city=city, explicit=True)
    parts = [x.strip() for x in re.split("[,;，]", t) if x.strip()]
    marker = re.search(
        r"(?:^|[,;\s]+)(?:near(?:by)?|opposite|opp\.?|landmark(?: is)?|beside|next to|पास में)\s*[:=-]?\s+(.+)$",
        t,
        re.I,
    )
    if marker:
        landmark = marker[1].strip(" ,")
        if "," in landmark and not city:
            landmark, place = landmark.rsplit(",", 1)
            if re.fullmatch(r"[^\d,]{2,45}", place):
                draft.update(city=place.strip(), explicit=True)
        draft["landmark"] = landmark.strip()
        t = t[: marker.start()].strip(" ,")
    elif parts and re.search(" (?:ke paas|के पास|அருகில்)$", parts[-1], re.I):
        draft["landmark"] = re.sub(
            " (?:ke paas|के पास|அருகில்)$", "", parts[-1], flags=re.I
        )
        t = ", ".join(parts[:-1])
    elif (
        city
        and len(parts) >= 3
        and not re.search(r"\b(road|street|lane|sector|nagar|rd|st)\b", parts[-1], re.I)
    ):
        draft["landmark"] = parts.pop()
        t = ", ".join(parts)
    if re.search(r"\d", t) and not re.search(r"\d{9}", t):
        draft["line1"] = re.sub(r"\s*,\s*", ", ", t)
    elif t and not pin and not city and not marker and "line1" in draft:
        if not draft.get("landmark"):
            draft["landmark"] = t
        elif not draft.get("explicit"):
            draft.update(city=t, explicit=True)
    code = draft.get("pincode", "")
    expected = PREFIX.get(code[:3]) if len(code) == 6 else None
    if not draft.get("explicit"):
        draft["city"] = expected or c.get("city", "")
    if expected and canonical(draft["city"]) != canonical(expected):
        return "conflict", {}
    if code and not re.fullmatch("[1-9][0-9]{5}", code):
        return "pin", {}
    result = {k: draft.get(k, "") for k in ("line1", "landmark", "city", "pincode")}
    return next((k for k, v in result.items() if not v), None), result


# Local nearest-example classifier for non-transactional routing only.
TRAIN = {
    "person": [
        "can i talk with a person",
        "put me through to support",
        "speak to someone real",
        "connect me to a support executive",
        "किसी से बात करनी है",
        "kisi se baat karni hai",
        "யாரிடமாவது பேச வேண்டும்",
    ],
    "received": [
        "parcel has arrived already",
        "got my package already",
        "i have received my order",
        "मिल चुका है",
        "parcel mil gaya hai",
        "பார்சல் கிடைத்தது",
    ],
    "address": [
        "my delivery location is incorrect",
        "please change my address",
        "the address is wrong",
        "change my shipping details",
        "पता गलत है",
        "address galat hai",
        "முகவரி தவறு",
    ],
    "greeting": [
        "hello there",
        "hi there",
        "good morning",
        "hey hello",
        "नमस्ते",
        "வணக்கம்",
    ],
}


def features(s):
    s = " " + re.sub(r"[^\w\u0900-\u097f\u0b80-\u0bff]+", " ", s.lower()).strip() + " "
    return Counter(s[i : i + 3] for i in range(len(s) - 2))


examples = [
    (category, features(t)) for category, phrases in TRAIN.items() for t in phrases
]


def classify(t):
    if re.search(r"\d|@", t) or len(t) > 120:
        return None
    x = features(t)

    def norm(v):
        return sqrt(sum(n * n for n in v.values())) or 1

    score, category = max(
        (sum(x[k] * n for k, n in y.items()) / (norm(x) * norm(y)), cat)
        for cat, y in examples
    )
    return category if score >= 0.62 else None

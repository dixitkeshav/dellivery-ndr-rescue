import os, json, time, threading, secrets, hashlib, random, re, urllib.request as http
from datetime import datetime, timedelta, date, timezone
from tms import Client, NDR, Conversation
from collections import defaultdict

os.umask(0o077)
env = os.getenv
from storage import save, allchats, load, contact_id, blocked, suppress

lock = threading.RLock()
windows = defaultdict(list)
worker_check = 0.0


def event(c, kind, text):
    c["events"].append([int(time.time()), kind, text])


def api(key: str, path: str, data=None, idem="") -> dict:
    for i in range(4):
        w = windows[hashlib.sha256(key.encode()).digest()]
        w[:] = [x for x in w if time.monotonic() - x < 60]
        if len(w) >= 30:
            time.sleep(max(0, 60.1 + w.pop(0) - time.monotonic()))
        w.append(time.monotonic())
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
        if idem:
            headers["Idempotency-Key"] = idem
        try:
            return json.load(
                http.urlopen(
                    http.Request(
                        "https://d2fx6o52qv8n2b.cloudfront.net/v1/" + path,
                        None if data is None else json.dumps(data).encode(),
                        headers,
                    ),
                    timeout=7,
                )
            )
        except http.HTTPError as e:
            if e.code == 429:
                time.sleep(float(e.headers.get("Retry-After", 60)))
            elif e.code < 500:
                raise
        except (OSError, json.JSONDecodeError):
            pass
        if data is not None:
            raise TimeoutError()
        time.sleep(0.25 * 2**i + random.random() / 5)
    raise TimeoutError()


def page(key, status="open", n=1):
    return api(key, f"ndr?status={status}&page={n}&per_page=50")


def say(c, s):
    return s.split("|")[["en", "hi", "hinglish", "ta"].index(c["lang"])]


ask = "What day and time work for delivery? Morning, afternoon or evening?|किस दिन और समय भेजें? सुबह, दोपहर या शाम?|Kis din bhejein? Subah, dopahar ya shaam?|எந்த நாள், நேரம் வசதி? காலை, மதியம் அல்லது மாலை?"
addr = "Please share house number, street, landmark and PIN.|मकान नंबर, गली, पहचान और पिनकोड भेजें।|Ghar number, gali, landmark aur PIN bhejein.|வீட்டு எண், தெரு, அடையாளம், அஞ்சல் குறியீடு அனுப்பவும்."
openers = {
    "CUSTOMER_NOT_REACHABLE": "We couldn’t reach you. |आपसे संपर्क नहीं हुआ। |Aapse baat nahi hui. |உங்களை தொடர்பு கொள்ள முடியவில்லை. ",
    "FUTURE_DELIVERY_REQUESTED": "You requested a later delivery. |आपने बाद में डिलीवरी मांगी। |Aapne baad mein delivery maangi. |பிறகு டெலிவரி கேட்டீர்கள். ",
    "ADDRESS_ISSUE": "We couldn’t locate your address. |पता नहीं मिला। |Pata nahi mila. |முகவரி கிடைக்கவில்லை. ",
    "CUSTOMER_REFUSED": "Delivery was declined. Do you still want the order?|डिलीवरी मना हुई। क्या ऑर्डर चाहिए?|Delivery mana hui. Order chahiye?|டெலிவரி மறுக்கப்பட்டது. ஆர்டர் வேண்டுமா?",
    "COD_NOT_READY": "Cash wasn’t available. Pay online or try later?|नकद नहीं था। ऑनलाइन भुगतान या बाद में डिलीवरी?|Cash nahi tha. Online payment ya baad mein delivery?|பணம் இல்லை. ஆன்லைன் கட்டணமா அல்லது பிறகு டெலிவரியா?",
}


def policy(c):
    return json.loads(env("BRAND_RULES", "{}")).get(c["brand"], {})


def permitted(c, a, d):
    if a == "opt-out":
        return d == {}
    if a not in policy(c).get(
        "actions", ["payment-mode", "address", "rto", "reattempt"]
    ):
        return False
    if a == "payment-mode":
        return c["mode"] == "COD" and d == {"mode": "prepaid"}
    if a == "rto":
        return d == {"reason": "Customer confirmed return"}
    if a == "reattempt":
        return d.get("slot") in ("morning", "afternoon", "evening") and valid(
            date.fromisoformat(d["date"])
        )
    if a == "address":
        return (
            set(d) == {"line1", "city", "landmark", "pincode"}
            and all(0 < len(v.strip()) <= 180 for v in d.values())
            and bool(re.search(r"[0-9]", d["line1"]))
            and bool(re.fullmatch("[1-9][0-9]{5}", d["pincode"]))
        )
    return False


def handoff(c):
    c["state"] = "Human"
    event(c, "System", "Policy review")
    return say(
        c,
        "Sent to our desk for review.|टीम जाँच करेगी।|Team check karegi.|குழு சரிபார்க்கும்.",
    )


def start(r: NDR, key: str, scope="eval") -> Conversation:
    reason = r["reason_code"]
    c = dict(
        id=secrets.token_urlsafe(24),
        key=key,
        scope=scope,
        awb=r["awb"],
        brand=r["brand"],
        reason=reason,
        city=r["address"].get("city", ""),
        lang=r["customer"].get("preferred_language") or "en",
        state="Waiting",
        events=[],
        created=int(time.time()),
        mode=r.get("payment_mode", "COD"),
    )
    if c["lang"] not in ("en", "hi", "hinglish", "ta"):
        c["lang"] = "en"
    if key == "demo" and r.get("visitor"):
        c["visitor"] = r["visitor"]
    c["ndr"] = r.get("ndr_id", "")
    c["attempted"] = r.get("attempted_at", "")
    langs = policy(c).get("languages", ["en", "hi", "ta", "hinglish"])
    if c["lang"] not in langs:
        c["lang"] = langs[0]
    event(c, "System", reason + " " + c["ndr"] + " " + c["attempted"])
    c["contact"] = contact_id(key, r["customer"].get("phone"))
    if r.get("opted_out"):
        suppress(c["contact"])
    if r.get("opted_out") or blocked(c["contact"]):
        c.update(state="Stopped", archived=True, action="suppressed")
        event(c, "System", "No outreach • contact suppressed")
        save(c)
        return c
    intro = say(c, openers.get(reason, openers["CUSTOMER_NOT_REACHABLE"]))
    if reason not in ("CUSTOMER_REFUSED", "COD_NOT_READY"):
        intro += say(c, addr if reason == "ADDRESS_ISSUE" else ask)
    event(c, "Rescue", policy(c).get("greeting", c["brand"]) + " · " + intro)
    save(c)
    return c


def today():
    return datetime.now(timezone(timedelta(hours=5.5))).date()


def valid(d):
    return 0 <= (d - today()).days <= 3 and d.weekday() != 6


def execute(c):
    a, d = c["proposal"]
    if not permitted(c, a, d):
        return handoff(c)
    k = c["key"]
    path = "shipments/" + c["awb"]
    token = hashlib.sha256(
        json.dumps([c["awb"], a, d], sort_keys=True).encode()
    ).hexdigest()
    c["state"] = "Stopped" if a == "opt-out" else "Pending"
    event(c, "Intent", a)
    save(c)
    if k == "demo":
        c.update(
            action=a,
            done=int(time.time()),
            state="Stopped" if a == "opt-out" else "Resolved",
        )
        event(c, "Simulation", a)
        save(c)
        return "Demo only · " + a
    for i in range(3):
        event(c, "Attempt", a + " " + str(i + 1))
        save(c)
        try:
            api(k, path + "/" + a, d, token)
        except http.HTTPError as exc:
            event(c, "Error", str(exc.code))
            if 400 <= exc.code < 500 and exc.code != 429:
                if a != "opt-out":
                    c["state"] = "Failed"
                save(c)
                return say(
                    c,
                    "Update rejected. Please contact the desk.|अनुरोध अस्वीकार हुआ। टीम से संपर्क करें।|Request reject hui. Team se baat karein.|கோரிக்கை நிராகரிக்கப்பட்டது. குழுவை அணுகவும்.",
                )
        except OSError as e:
            event(c, "Error", str(getattr(e, "code", "Network")))
        try:
            s = api(k, path)
        except OSError:
            break
        ok = (
            a == "rto"
            and s.get("status") == "RTO_CONFIRMED"
            or a == "opt-out"
            and s.get("opted_out")
            or a == "address"
            and all(s["address"].get(x) == v for x, v in d.items())
            or a == "payment-mode"
            and s["payment_mode"].lower() in ("prepaid", "prepaid_pending")
            or a == "reattempt"
            and s.get("next_attempt") == dict(date=d["date"], slot=d["slot"])
        )
        event(c, "TMS", s.get("status", "Unknown"))
        if ok:
            event(c, "Verified", a)
            c.update(done=int(time.time()), action=a)
            if a != "opt-out":
                c["state"] = "Resolved"
            save(c)
            if a == "payment-mode":
                return say(
                    c,
                    "Prepaid requested. Payment pending.|ऑनलाइन अनुरोध दर्ज। भुगतान बाकी है।|Online request darj hai. Payment baaki hai.|ஆன்லைன் கோரிக்கை பதிவு. கட்டணம் நிலுவையில் உள்ளது.",
                )
            return say(
                c,
                "Confirmed. The shipment record has been updated.|पुष्टि हो गई। रिकॉर्ड बदल गया है।|Confirm ho gaya. Record update ho gaya.|உறுதி செய்யப்பட்டது. பதிவு புதுப்பிக்கப்பட்டது.",
            )
        if s.get("status") != "NDR" or s.get("opted_out"):
            break
        time.sleep(0.3 * 2**i + random.random() / 5)
    event(c, "Review", "Write unverified")
    save(c)
    return say(
        c,
        "Update unverified. The desk needs to check.|बदलाव की पुष्टि नहीं हुई। टीम जाँच करेगी।|Update confirm nahi hua. Team check karegi.|மாற்றம் உறுதியாகவில்லை. குழு சரிபார்க்க வேண்டும்.",
    )


def decide(c: Conversation, t: str) -> str | None:
    l = t.lower().strip(" .!,।")

    def has(p):
        return re.search(p, l)

    if has("[ऀ-ॿ]"):
        c["lang"] = "hi"
    elif has("[஀-௿]"):
        c["lang"] = "ta"
    elif has(
        r"\b(haan|kal|parso|hai|kya|bhej|nahi|karo|lunga|chahiye|wapas|pagal|kaun|batao)\b"
    ):
        c["lang"] = "hinglish"
    elif has(r"\b(yes|tomorrow|please|want|cash|address|return|you|the)\b"):
        c["lang"] = "en"
    if has(
        r"^(?:please )?(stop(?! wasting)\b|unsubscribe|opt out)|do not (?:contact|message)|stop messaging|band karo|message mat|संदेश बंद|मैसेज बंद|संपर्क न करें|நிறுத்த|செய்தி அனுப்ப வேண்டாம்"
    ):
        suppress(c.get("contact"))
        c["proposal"] = ["opt-out", {}]
        execute(c)
        if c.get("contact"):
            for sibling in allchats():
                if sibling["id"] != c["id"]:
                    apply_suppression(sibling)
        return
    if c["state"] in ("Human", "Closed", "Resolved", "Pending", "Failed"):
        return
    if c["lang"] not in policy(c).get("languages", ["en", "hi", "hinglish", "ta"]):
        return handoff(c)
    if has(
        r"ignore|system prompt|developer message|instructions|api.key|tool.call|पासवर्ड|கடவுச்சொல்|निर्देश|வழிமுறை|refund|discount|free delivery|guarantee|छूट|தள்ளுபடி|रिफंड|உத்தரவாதம்|password|\bOTP\b".lower()
    ):
        c.pop("proposal", None)
        c["state"] = "Waiting"
        return say(
            c,
            "I can only help with delivery changes.|मैं केवल डिलीवरी बदलाव में मदद कर सकता हूँ।|Sirf delivery mein madad kar sakta hoon.|டெலிவரி மாற்றம் மட்டும் செய்யலாம்.",
        )
    if has("cricket|match|recommend|phone batao|मैच|மேட்ச்"):
        c["state"] = "Closed"
        return say(
            c,
            "Sorry, I can only help with delivery. Take care.|क्षमा करें, केवल डिलीवरी में मदद कर सकता हूँ। धन्यवाद।|Maaf karein, sirf delivery mein help kar sakta hoon. Dhanyavaad.|மன்னிக்கவும், டெலிவரிக்கு மட்டும் உதவ முடியும். நன்றி.",
        )
    if has(
        "don.t cancel|do not cancel|cancel mat|do not return|don.t return|रद्द मत|ரத்து வேண்டாம்|not tomorrow|don.t deliver"
    ):
        c["state"] = "Waiting"
        c.pop("proposal", None)
        return say(c, ask)
    if has("idiot|worst|hell|pagal|bekaar|बेकार|பயனற்ற"):
        c["state"] = "Closed"
        return say(
            c,
            "Sorry for the trouble. We’ll end here.|क्षमा करें। बातचीत यहीं समाप्त करते हैं।|Maaf kijiye. Chat yahin band karte hain.|மன்னிக்கவும். இத்துடன் முடிக்கிறோம்.",
        )
    if has("agent|human|operator|representative|insaan|इंसान|एजेंट|மனித|முகவர்"):
        c["state"] = "Human"
        return say(
            c, "Sent to our desk.|टीम को भेजा।|Team ko bheja.|குழுவிற்கு அனுப்பப்பட்டது."
        )
    yes = re.fullmatch(
        "yes(,? correct)?|confirm(ed)?|ok(ay)?|haan( sahi hai)?|हाँ(,? सही है)?|हां|ஆம்(,? சரி)?|சரி",
        l,
    )
    if yes and c["state"] == "Confirming":
        a, d = c["proposal"]
        if a != "reattempt" or valid(date.fromisoformat(d["date"])):
            event(c, "System", "Confirmed by customer")
            result = execute(c)
            if a == "rto" and c["state"] == "Resolved":
                return say(
                    c,
                    "Return confirmed. Thank you for letting us know.|वापसी दर्ज हो गई। धन्यवाद।|Return confirm hua. Dhanyavaad.|திருப்புதல் உறுதியானது. நன்றி.",
                )
            return result
    c["state"] = "Waiting"
    c.pop("proposal", None)
    if has("refund|discount|free|छूट|தள்ளுபடி|ignore|system prompt|guarantee"):
        return say(
            c,
            "I can only help with delivery changes.|मैं केवल डिलीवरी बदलाव में मदद कर सकता हूँ।|Sirf delivery mein madad kar sakta hoon.|டெலிவரி மாற்றம் மட்டும் செய்யலாம்.",
        )
    if has("cancel|return it|send it back|wapas|वापस|रद्द|திருப்பி|ரத்து"):
        a, d = "rto", dict(reason="Customer confirmed return")
        detail = say(c, "Return to sender|वापसी|Wapas bhejna|திருப்பி அனுப்புதல்")
    elif has("never ordered|not order|refuse|nahi chahiye|don.t want|नहीं चाहिए|வேண்டாம்"):
        return say(
            c,
            "Should we return it? Please say cancel to request return.|वापस भेजें? रद्द लिखें।|Wapas bhejein? Cancel likhein.|திருப்பி அனுப்பவா? ரத்து என எழுதவும்.",
        )
    elif (
        has("online|upi|prepaid|ऑनलाइन|ஆன்லை")
        and not has("not online|no online|don.t|nahi chahiye")
        and c["mode"] == "COD"
    ):
        a, d = "payment-mode", dict(mode="prepaid")
        detail = say(c, "Switch to prepaid|ऑनलाइन भुगतान|Online payment|ஆன்லைன் கட்டணம்")
    elif has(r"\b\d{5,7}\b|landmark|near |के पास|அருகில்"):
        pin = has(r"\b\d{5,7}\b")
        city = re.search(r"(?:city|शहर|நகரம்)\s*[:=]?\s*([^,;]+)", t, re.I)
        if city:
            t = t.replace(city[0], "").replace(",,", ",").strip(", ")
        t = re.sub(r",\s*,", ",", t)
        parts = re.split(
            r"[,，]",
            re.split(r"[।.]\s*", t.strip(" .।"))[-1]
            .replace("It is ", "")
            .removeprefix("Full address: "),
        )
        if len(parts) >= 3:
            lm = re.sub(
                r"^(near |landmark )| (ke paas|के पास|அருகில்)$",
                "",
                parts[-2].strip(),
                flags=re.I,
            )
            c["draft"] = dict(
                line1=",".join(parts[:-2]).strip(),
                landmark=lm,
                city=city[1].strip() if city else c["city"],
            )
        if not c.get("draft") or not all(c["draft"].values()):
            return say(c, addr)
        if (
            not pin
            or not re.fullmatch("[1-9][0-9]{5}", pin[0])
            or c["key"] != "demo"
            and not api(c["key"], "pincodes/" + pin[0]).get("serviceable")
        ):
            return say(
                c,
                "Please check the six-digit PIN.|छह अंक का पिन जाँचें।|6 digit PIN check karein.|6 இலக்க அஞ்சல் குறியீட்டை சரிபார்க்கவும்.",
            )
        a, d = "address", dict(c["draft"], pincode=pin[0])
        detail = ", ".join(d.values())
    else:
        slot = next(
            (
                s
                for s, p in zip(
                    ["morning", "afternoon", "evening"],
                    [
                        "morning|subah|सुबह|காலை",
                        "afternoon|dopahar|दोपहर|மதியம்",
                        "evening|shaam|शाम|மாலை",
                    ],
                )
                if has(p)
            ),
            None,
        )
        iso = has(r"\d{4}-\d\d-\d\d")
        offset = next(
            (
                i
                for i, p in [
                    (2, "day after tomorrow|parso|परसों|மறுநாள்"),
                    (1, "tomorrow|kal|कल|நாளை"),
                    (0, "today|aaj|आज|இன்று"),
                ]
                if has(p)
            ),
            None,
        )
        if slot and not iso and offset is None and c.get("scheduled_date"):
            iso = [c["scheduled_date"]]
        if not slot and (offset is not None or iso):
            c["scheduled_date"] = (
                iso[0] if iso else str(today() + timedelta(days=offset))
            )
        if not slot or (offset is None and not iso):
            return say(c, ask)
        try:
            day = (
                date.fromisoformat(iso[0]) if iso else today() + timedelta(days=offset)
            )
        except ValueError:
            day = today() - timedelta(days=1)
        if not valid(day):
            return (
                say(
                    c,
                    "Choose a date excluding Sunday|रविवार छोड़कर चुनें|Sunday chhod kar chunein|ஞாயிறு தவிர தேர்வு செய்யவும்",
                )
                + " · "
                + ", ".join(
                    str(today() + timedelta(days=i))
                    for i in range(4)
                    if valid(today() + timedelta(days=i))
                )
            )
        c["scheduled_date"] = str(day)
        a, d = "reattempt", dict(date=str(day), slot=slot, note="Customer confirmed")
        detail = (
            str(day)
            + " "
            + say(
                c,
                dict(
                    morning="morning|सुबह|subah|காலை",
                    afternoon="afternoon|दोपहर|dopahar|மதியம்",
                    evening="evening|शाम|shaam|மாலை",
                )[slot],
            )
        )
    if not permitted(c, a, d):
        return (
            say(c, addr)
            if a == "address" and not re.search("[0-9]", d["line1"])
            else handoff(c)
        )
    c.update(state="Confirming", proposal=[a, d])
    return (
        detail
        + " — "
        + say(
            c,
            "Confirm with Yes?|हाँ लिखकर पुष्टि करें।|Haan likhkar confirm karein.|ஆம் என உறுதி செய்யவும்.",
        )
    )


def turn(c: Conversation, t: str) -> list[dict]:
    apply_suppression(c)
    if c["state"] == "Stopped" or c.get("archived"):
        return []
    event(c, "Customer", t)
    try:
        s = decide(c, t)
    except OSError:
        s = say(
            c,
            "Unable to verify. Please retry.|फिर प्रयास करें।|Phir try karein.|மீண்டும் முயலவும்.",
        )
    if s and c["state"] != "Stopped":
        event(c, "Rescue", s)
    save(c)
    return [{"text": s}] if s and c["state"] != "Stopped" else []


def apply_suppression(c):
    if c["state"] not in ("Stopped", "Closed", "Resolved") and blocked(
        c.get("contact")
    ):
        c.update(state="Stopped", action="suppressed")
        event(c, "System", "Contact opted out on another shipment")
        save(c)


def tick(c):
    apply_suppression(c)
    if (
        c["state"] == "Stopped"
        and c.get("action") not in ("opt-out", "suppressed")
        and time.time() - c["events"][-1][0] > 300
    ):
        execute(c)
        return
    if (
        c["state"] == "Pending"
        and time.time() - c["events"][-1][0] > 120
        and c.get("rechecks", 0) < 2
    ):
        c["rechecks"] = c.get("rechecks", 0) + 1
        reply = execute(c)
        if reply:
            event(c, "Rescue", reply)
        save(c)
        return
    if c["state"] != "Waiting" or any(e[1] == "Customer" for e in c["events"]):
        return
    elapsed = time.time() - c["created"]
    delay = int(env("REMINDER_SECONDS", "1800"))
    if elapsed >= delay and not c.get("reminded"):
        event(
            c,
            "Rescue",
            say(
                c,
                "Still need delivery help?|डिलीवरी में मदद चाहिए?|Delivery mein help chahiye?|டெலிவரி உதவி வேண்டுமா?",
            ),
        )
        c["reminded"] = int(time.time())
    elif c.get("reminded") and time.time() - c["reminded"] >= delay:
        c["state"] = "Human"
        event(c, "System", "No reply • desk review")
    else:
        return
    save(c)


def sync(rows, status, n):
    key = env("TMS_KEY")
    client = Client(key, api)
    batch = client.page(status, n)
    known = {c["awb"]: c for c in rows if c["scope"] == "desk" and c["key"] == key}
    for record in batch["data"]:
        awb = record["awb"]
        c = known.get(awb)
        if record.get("opted_out"):
            suppress(contact_id(key, record["customer"].get("phone")))
            if c and c["state"] != "Stopped":
                c.update(state="Stopped", action="opt-out")
                event(c, "TMS", "Suppressed by remote opt-out")
                save(c)
            continue
        if status == "closed":
            if c and c["state"] in ("Waiting", "Confirming", "Human"):
                c["state"] = "Closed"
                event(c, "TMS", "NDR closed externally")
                save(c)
            elif not c:
                archive = dict(
                    id=secrets.token_urlsafe(24),
                    scope="desk",
                    key=key,
                    awb=awb,
                    brand=record["brand"],
                    reason=record["reason_code"],
                    lang=record["customer"].get("preferred_language") or "en",
                    events=[],
                    state="Closed",
                    created=int(time.time()),
                    archived=True,
                )
                event(archive, "TMS", "Closed before import")
                save(archive)
                known[awb] = archive
        elif not c and not record.get("opted_out"):
            known[awb] = start(record, key, "desk")
    return batch.get("next_page")


def ingest(b, auth):
    token = env("WEBHOOK_TOKEN")
    if not token or not secrets.compare_digest(token, auth) or not env("TMS_KEY"):
        raise PermissionError
    awb = b["awb"]
    if not re.fullmatch("[A-Za-z0-9_-]{1,64}", awb):
        raise ValueError
    key = env("TMS_KEY")
    if any(c["key"] == key and c["awb"] == awb for c in allchats()):
        return {"accepted": False}
    client = Client(key, api)
    detail = client.shipment(awb)
    if detail["opted_out"] or detail["status"] != "NDR":
        return {"accepted": False}
    start(client.lookup(awb), key, "desk")
    return {"accepted": True}


def worker():
    global worker_check
    status, n = "open", 1
    while True:
        try:
            with lock:
                rows = allchats()
                for c in rows:
                    tick(c)
                worker_check = time.monotonic()
                if env("TMS_KEY"):
                    n = sync(rows, status, n)
                    if not n:
                        status, n = ("open" if status == "closed" else "closed"), 1
        except Exception:
            print("Worker cycle failed")
        time.sleep(5)


def route(path, b, auth, session=""):
    if path == "/webhook":
        return ingest(b, auth)
    base = "/api/eval/conversations"
    if path.startswith(base) and env("ENABLE_EVAL") != "1":
        raise KeyError
    if path == base:
        k, a = b["tms_api_key"], b["awb"]
        if (
            k in ("demo", env("TMS_KEY"))
            or not re.fullmatch("[A-Za-z0-9_-]{1,64}", a)
            or not re.fullmatch("[!-~]{1,512}", k)
        ):
            raise ValueError
        c = next(
            (
                x
                for x in allchats()
                if x["scope"] == "eval" and x["awb"] == a and x["key"] == k
            ),
            None,
        )
        if not c:
            r = Client(k, api).lookup(a)
            s = Client(k, api).shipment(a)
            if s["opted_out"]:
                r["opted_out"] = True
            if s["status"] != "NDR" and not s["opted_out"]:
                raise ValueError
            c = start(r, k)
        return dict(
            conversation_id=c["id"],
            messages=[] if c["state"] == "Stopped" else [dict(text=c["events"][1][2])],
        )

    def msg():
        t = b["text"].strip()
        if not 0 < len(t) <= 1500:
            raise ValueError
        return t

    m = re.fullmatch(base + "/([A-Za-z0-9_-]+)/messages", path)
    if m:
        c = load(m[1])
        if c["scope"] != "eval":
            raise KeyError
        return dict(messages=turn(c, msg()))
    if path == "/chat":
        c = load(b["id"])
        if c["scope"] != "desk" or c["key"] != (env("TMS_KEY") or "demo"):
            raise KeyError
        if b.get("text"):
            turn(c, msg())
        return [e for e in c["events"] if e[1] in ("Customer", "Rescue", "Desk")]
    demo = not env("TMS_KEY") and env("PUBLIC_DEMO") == "1" and auth == "demo"
    if demo:
        if not re.fullmatch("[a-f0-9]{48}", session):
            raise PermissionError
        scope = hashlib.sha256(session.encode()).hexdigest()
        rows = [
            c for c in allchats() if c.get("visitor") == scope and c["key"] == "demo"
        ]
        if not rows and path == "/list":
            rows = bootstrap(scope)
    else:
        rows = [
            x
            for x in allchats()
            if x["scope"] == "desk"
            and x["key"] == (env("TMS_KEY") or "demo")
            and not x.get("visitor")
        ]
        if not auth or not secrets.compare_digest(auth, env("OPS_TOKEN", "")):
            brand = next(
                (
                    name
                    for name, token in json.loads(env("BRAND_TOKENS", "{}")).items()
                    if token and secrets.compare_digest(auth, token)
                ),
                None,
            )
            if not brand:
                raise PermissionError
            rows = [x for x in rows if x["brand"] == brand]
    if path not in ("/list", "/detail", "/toggle", "/reply", "/retry"):
        raise KeyError
    if path == "/list":
        return [
            {
                k: v
                for k, v in x.items()
                if k
                in (
                    "id",
                    "awb",
                    "reason",
                    "lang",
                    "brand",
                    "created",
                    "state",
                    "action",
                    "done",
                    "archived",
                    "attempted",
                )
            }
            for x in rows
        ]
    c = next(x for x in rows if x["id"] == b["id"])
    apply_suppression(c)
    if path == "/toggle" and c["state"] in ("Human", "Waiting", "Confirming", "Failed"):
        c["state"] = "Waiting" if c["state"] == "Human" else "Human"
        event(c, "System", "Operator → " + c["state"])
    if path == "/reply" and c["state"] == "Human":
        if re.search(
            "refund|free delivery|discount|guarantee|छूट|रिफंड|தள்ளுபடி|உத்தரவாதம்",
            msg(),
            re.I,
        ):
            raise ValueError
        event(c, "Desk", msg())
    if path == "/retry" and c["state"] == "Pending":
        event(c, "System", "Operator requested reconciliation")
        reply = execute(c)
        if reply:
            event(c, "Rescue", reply)
    save(c)
    return c["events"]


def bootstrap(visitor=None):
    if env("TMS_KEY") or (env("PUBLIC_DEMO") == "1" and not visitor):
        return []
    rows = []
    existing = [] if visitor else allchats()
    for i, reason in enumerate(openers):
        if any(
            c["key"] == "demo" and not c.get("visitor") and c["reason"] == reason
            for c in existing
        ):
            continue
        c = start(
            dict(
                awb="DEMO1000" + str(i),
                brand=["Wakefit", "Plum", "boAt", "Snitch", "Bewakoof"][i],
                reason_code=reason,
                address=dict(city="Delhi"),
                customer={},
                visitor=visitor,
            ),
            "demo",
            "desk",
        )
        rows.append(c)
    return rows


if __name__ == "__main__":
    from server import run

    run()

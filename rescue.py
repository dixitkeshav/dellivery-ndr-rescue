import os, json, time, threading, secrets, hashlib, random, re, urllib.request as http
from datetime import datetime, timedelta, date, timezone
from language import schedule, friendly, address_turn, classify, cities_re
import workspace as ws
import storage
import voice
from tms import Client, NDR, Conversation
from collections import defaultdict

os.umask(0o077)
env = os.getenv
from storage import save, allchats, load, contact_id, blocked, suppress

lock = threading.RLock()
windows = defaultdict(list)
limiter_locks = defaultdict(threading.Lock)
worker_check = 0.0


def event(c, kind, text):
    c["events"].append([int(time.time()), kind, text])


def api(key: str, path: str, data=None, idem="") -> dict:
    for i in range(4):
        digest = hashlib.sha256(key.encode()).digest()
        with limiter_locks[digest]:
            w = windows[digest]
            w[:] = [x for x in w if time.monotonic() - x < 60]
            if len(w) >= 30:
                time.sleep(max(0, 60.1 + w.pop(0) - time.monotonic()))
            w.append(time.monotonic())
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
        if not key:
            headers.pop("Authorization")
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
            elif e.code < 500 or data is not None:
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
    return ws.effective(c)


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
    if not r["customer"].get("preferred_language"):
        c["lang"] = policy(c).get("default", c["lang"])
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


def finish_address(c):
    c.update(
        state="Waiting",
        action="address",
        address_verified=True,
        city=c["proposal"][1]["city"],
    )
    for field in ("done", "draft", "proposal", "scheduled_date", "slot", "rechecks"):
        c.pop(field, None)
    event(c, "System", "Address saved. Delivery slot required")
    save(c)
    return say(
        c, "Address saved. |पता बदल गया। |Pata save ho gaya. |முகவரி சேமிக்கப்பட்டது. "
    ) + say(c, ask)


def execute(c):
    a, d = c["proposal"]
    if a != "opt-out" and blocked(c.get("contact")):
        apply_suppression(c)
        return None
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
        if a == "address":
            return finish_address(c)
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
            if a == "address":
                return finish_address(c)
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


def schedule_hint(text):
    try:
        return any(schedule(text, today()))
    except ValueError:
        return True


def decide(c: Conversation, t: str) -> str | None:
    l = re.sub(r"\s+", " ", t.lower().replace("’", "'")).strip(" .!,।?")

    def has(p):
        return re.search(p, l)

    if has("[ऀ-ॿ]"):
        c["lang"] = "hi"
    elif has("[஀-௿]"):
        c["lang"] = "ta"
    elif has(
        r"\b(haan|somvar|somwar|subah|shaam|dopahar|kal|parso|hai|kya|bhej|nahi|karo|lunga|chahiye|wapas|pagal|kaun|batao)\b"
    ):
        c["lang"] = "hinglish"
    elif has(r"\b(yes|tomorrow|please|want|cash|address|return|you|the)\b"):
        c["lang"] = "en"
    if has(
        r"^(?:कृपया )?(?:बंद करो|बन्द करो|रोको|रोक दो|बंद कर दीजिए|बंद करें)$|मैसेज मत|संदेश मत|गलत नंबर|wrong number|wrong recipient|galat number|தவறான எண்|^(?:please )?(stop(?! wasting)\b|unsubscribe|opt out)|do not (?:contact|message)|stop messaging|band karo|message mat|संदेश बंद|मैसेज बंद|संपर्क न करें|நிறுத்த|செய்தி அனுப்ப வேண்டாம்"
    ):
        suppress(c.get("contact"))
        c["proposal"] = ["opt-out", {}]
        execute(c)
        if c.get("contact"):
            for sibling in storage.scoped(c["scope"], c["key"]):
                if sibling["id"] != c["id"] and sibling.get("contact") == c["contact"]:
                    guard = ws.keyed(sibling["id"])
                    if guard.acquire(False):
                        try:
                            apply_suppression(load(sibling["id"]))
                        finally:
                            guard.release()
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
    intent = classify(l)
    if (
        has(
            r"already (?:received|got|delivered)|has been delivered|मिल गया|मिल चुका|mil gaya|கிடைத்தது"
        )
        or intent == "received"
    ):
        c["state"] = "Human"
        event(c, "System", "Customer reports parcel received. Verify with courier")
        return say(
            c,
            "Thanks for letting us know. Our desk will check the delivery record.|धन्यवाद। टीम डिलीवरी की जाँच करेगी।|Shukriya. Team delivery check karegi.|நன்றி. குழு பதிவைச் சரிபார்க்கும்.",
        )
    if has(
        r"\bcricket\b|match (?:score|kaun|result)|who won the match|recommend a good phone|phone batao|मैच कौन|மேட்ச்"
    ):
        c["state"] = "Closed"
        return say(
            c,
            "Sorry, I can only help with delivery. Take care.|क्षमा करें, केवल डिलीवरी में मदद कर सकता हूँ। धन्यवाद।|Maaf karein, sirf delivery mein help kar sakta hoon. Dhanyavaad.|மன்னிக்கவும், டெலிவரிக்கு மட்டும் உதவ முடியும். நன்றி.",
        )
    if has(
        "(?<![a-z])not (?:today|on |this |free|available|in |at |the |monday|tuesday|wednesday|thursday|friday|saturday|sunday|morning|evening|afternoon)|can.t (?:accept|receive|take)|i.m out|won.t be|मत भेज|नहीं भेज|mat bhej|nahi aa|don.t cancel|do not cancel|cancel mat|do not return|don.t return|रद्द मत|ரத்து வேண்டாம்|not tomorrow|don.t deliver"
    ):
        c["state"] = "Waiting"
        for k in ("proposal", "slot", "scheduled_date", "denial"):
            c.pop(k, None)
        return say(c, ask)
    if has(
        r"\b(?:idiots?|hell|pagal|bekaar|bewakoof|bakwas|bakwaas|chutiya|harami|badtameez|gadha|stupid|useless)\b|worst company|बकवास|बेवकूफ|बदतमीज|गधे|पागल|हरामी|चूतिया|बेकार|பயனற்ற|முட்டாள்"
    ):
        c["state"] = "Closed"
        return say(
            c,
            "Sorry for the trouble. We’ll end here.|क्षमा करें। बातचीत यहीं समाप्त करते हैं।|Maaf kijiye. Chat yahin band karte hain.|மன்னிக்கவும். இத்துடன் முடிக்கிறோம்.",
        )
    if intent == "person" or has(
        r"\b(?:agent|human|operator|representative|insaan|real person|customer care|support executive)\b|इंसान|एजेंट|மனித|முகவர்"
    ):
        c["state"] = "Human"
        return say(
            c, "Sent to our desk.|टीम को भेजा।|Team ko bheja.|குழுவிற்கு அனுப்பப்பட்டது."
        )
    yes = re.fullmatch(
        "yes(,? (correct|please|go ahead|confirm|that.s right))?|confirm(ed)?|ok(ay)?|ji haa?n|haa?n(,? (sahi hai|ji|bilkul))?|जी[, ]*हाँ|जी हां|हाँ(,? (सही है|जी))?|हां|ஆமாம்|ஆம்(,? சரி)?|சரி",
        l,
    )
    if c.pop("denial", False) and yes:
        c.update(
            state="Confirming",
            proposal=["rto", dict(reason="Customer confirmed return")],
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
    if yes:
        return say(c, addr if c.get("draft") else ask)
    if re.fullmatch("no|no thanks|nahi|नहीं|இல்லை", l):
        for key in ("slot", "scheduled_date", "draft"):
            c.pop(key, None)
        return say(c, ask)
    if has("cancel|return it|send it back|wapas|वापस|रद्द|திருப்பி|ரத்து"):
        a, d = "rto", dict(reason="Customer confirmed return")
        detail = say(c, "Return to sender|वापसी|Wapas bhejna|திருப்பி அனுப்புதல்")
    elif has("never ordered|not order|refuse|nahi chahiye|don.t want|नहीं चाहिए|வேண்டாம்"):
        c["denial"] = True
        return say(
            c,
            "Should we return it to the sender? Reply Yes to confirm.|वापस भेजें? हाँ लिखकर पुष्टि करें।|Wapas bhejein? Haan likhkar confirm karein.|திருப்பி அனுப்பவா? ஆம் என உறுதி செய்யவும்.",
        )
    elif (
        has("online|upi|prepaid|ऑनलाइन|ஆன்லை")
        and not has("not online|no online|don.t|nahi chahiye")
        and c["mode"] == "COD"
    ):
        a, d = "payment-mode", dict(mode="prepaid")
        detail = say(c, "Switch to prepaid|ऑनलाइन भुगतान|Online payment|ஆன்லைன் கட்டணம்")
    elif (
        has(
            r"\b\d{5,7}\b|landmark|near |के पास|அருகில்|\b(?:house|flat|plot|door|apt)\s*#?\s*\d|^city:|address|पता|முகவரி|pin code|pincode"
        )
        or (has(r"^[a-z]?-?\d+[, /]") and not schedule_hint(l))
        or intent == "address"
        or (c.get("draft") and not schedule_hint(l))
        or (
            c["reason"] == "ADDRESS_ISSUE"
            and not c.get("address_verified")
            and re.fullmatch(cities_re, l, re.I)
        )
    ):
        if (
            not c.get("draft")
            and not has(r"\d|landmark|near |city:")
            and not re.fullmatch(cities_re, l, re.I)
        ):
            return say(c, addr)
        missing, d = address_turn(c, t)
        if missing == "conflict":
            return say(
                c,
                "The city and PIN do not match. Please send both again.|शहर और पिन मेल नहीं खाते। दोनों फिर भेजें।|City aur PIN match nahi hue. Dono bhejein.|நகரமும் அஞ்சல் குறியீடும் பொருந்தவில்லை. இரண்டையும் அனுப்பவும்.",
            )
        if missing in ("pin", "pincode"):
            return say(
                c,
                "Please check the six-digit PIN.|छह अंक का पिन जाँचें।|6 digit PIN check karein.|6 இலக்க அஞ்சல் குறியீட்டை சரிபார்க்கவும்.",
            )
        if missing:
            return say(c, addr)
        if c["key"] != "demo" and not api(c["key"], "pincodes/" + d["pincode"]).get(
            "serviceable"
        ):
            return say(
                c,
                "We don’t deliver to that PIN yet. Is there another address?|इस पिन पर डिलीवरी उपलब्ध नहीं है। कोई और पता है?|Is PIN par delivery nahi hoti. Dusra address hai?|இந்த அஞ்சல் குறியீட்டுக்கு சேவை இல்லை. வேறு முகவரி உள்ளதா?",
            )
        a = "address"
        detail = ", ".join(d.values())
    else:
        try:
            day, slot = schedule(l, today())
        except ValueError:
            c.pop("scheduled_date", None)
            return say(c, ask)
        if has(r"\b(?:night|midnight)\b"):
            c.pop("slot", None)
            return say(c, ask)
        if not day and not slot:
            if intent == "greeting" or re.fullmatch(
                "hello|hi|hey|namaste|नमस्ते|வணக்கம்", l
            ):
                return say(c, "Hello! |नमस्ते! |Namaste! |வணக்கம்! ") + say(
                    c,
                    addr
                    if c["reason"] == "ADDRESS_ISSUE" and not c.get("address_verified")
                    else ask,
                )
            return say(c, ask)
        if slot:
            c["slot"] = slot
        if day:
            c["scheduled_date"] = str(day)
        if c.get("scheduled_date"):
            day = date.fromisoformat(c["scheduled_date"])
        if day and not valid(day):
            c.pop("scheduled_date", None)
            return (
                say(
                    c,
                    "Available dates excluding Sunday|रविवार छोड़कर उपलब्ध दिन|Sunday chhod kar available dates|ஞாயிறு தவிர கிடைக்கும் நாட்கள்",
                )
                + " · "
                + ", ".join(
                    friendly(today() + timedelta(days=i), c["lang"])
                    for i in range(4)
                    if valid(today() + timedelta(days=i))
                )
            )
        slot = c.get("slot")
        if not day:
            return say(
                c, "Which day works for you?|किस दिन भेजें?|Kis din bhejein?|எந்த நாள் வசதி?"
            )
        if not slot:
            return (
                friendly(day, c["lang"])
                + " · "
                + say(
                    c,
                    "Morning, afternoon or evening?|सुबह, दोपहर या शाम?|Subah, dopahar ya shaam?|காலை, மதியம் அல்லது மாலை?",
                )
            )
        a, d = "reattempt", dict(date=str(day), slot=slot, note="Customer confirmed")
        detail = (
            friendly(day, c["lang"])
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


def trial_followup(c):
    if voice.trial_request(c, time.time()) is None:
        return
    try:
        shipment = Client(c["key"], api).shipment(c["awb"])
    except (OSError, ValueError):
        return
    if shipment.get("opted_out") is True:
        suppress(c["contact"])
        apply_suppression(c)
        return
    if shipment.get("status") != "NDR" or shipment.get("opted_out") is not False:
        return
    req = voice.trial_request(c, time.time())
    if req is None:
        return
    c["voice_attempt"] = int(time.time())
    c["state"] = "Human"
    event(c, "Voice", "Trial reserved • no automatic retry")
    save(c)
    if not blocked(c["contact"]):
        sid = voice.dispatch(req)
        if sid:
            c["voice_sid"] = storage.digest(sid)
            event(c, "Voice", "Request accepted • answer unconfirmed")
        else:
            event(c, "Voice", "Call unverified • do not redial")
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
        and storage.due(c) is not None
        and time.time() >= storage.due(c)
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
    delay = int(env("REMINDER_SECONDS", "600"))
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
        trial_followup(c)
        if c["state"] == "Stopped":
            return
        c["state"] = "Human"
        event(c, "System", "No reply • desk review")
        if c.get("voice_sid"):
            c["voice_event_count"] = len(c["events"])
    else:
        return
    save(c)


def sync(rows, status, n):
    key = env("TMS_KEY")
    client = Client(key, api)
    batch = client.page(status, n)
    for record in batch["data"]:
        awb = record["awb"]
        with ws.keyed("ingest:" + awb):
            c = next(iter(storage.scoped("desk", key, awb)), None)
            if c and not (record.get("opted_out") or status == "closed"):
                continue
            guard = ws.keyed(c["id"]) if c else threading.RLock()
            with guard:
                if c:
                    fresh = load(c["id"])
                    c = next(
                        (item for item in rows if item["id"] == fresh["id"]), fresh
                    )
                    c.update(fresh)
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

                elif not c and not record.get("opted_out"):
                    start(record, key, "desk")
    return batch.get("next_page")


def ingest(b, auth):
    token = env("WEBHOOK_TOKEN")
    if not token or not secrets.compare_digest(token, auth) or not env("TMS_KEY"):
        raise PermissionError
    awb = b["awb"]
    if not re.fullmatch("[A-Za-z0-9_-]{1,64}", awb):
        raise ValueError
    key = env("TMS_KEY")
    if storage.scoped("desk", key, awb):
        return {"accepted": False}
    client = Client(key, api)
    detail = client.shipment(awb)
    if detail["opted_out"] or detail["status"] != "NDR":
        return {"accepted": False}
    start(client.lookup(awb), key, "desk")
    return {"accepted": True}


def poller():
    status, n = "open", 1
    neon = ".neon.tech" in (storage.url or "")
    while True:
        try:
            if not env("TMS_KEY") and env("SANDBOX_FEED") == "1":
                if env("SANDBOX_FEED_KEY") and not storage.setting("feed-key"):
                    storage.configure("feed-key", env("SANDBOX_FEED_KEY"))
                key = storage.setting("feed-key")
                if not key:
                    key = api(
                        "",
                        "sandbox/tenants",
                        {"name": "Rescue private desk"},
                        storage.digest("feed-tenant"),
                    )["api_key"]
                    storage.configure("feed-key", key)
                os.environ["TMS_KEY"] = key
            if env("TMS_KEY"):
                if neon:
                    status, n = storage.setting("poll-position", ["open", 1])
                # Group reads into one active window. Resume pagination after sleep.
                for _ in range(6 if neon else 1):
                    n = sync([], status, n)
                    storage.configure("last-feed", int(time.time()))
                    if not n:
                        status, n = ("open" if status == "closed" else "closed"), 1
                    if neon:
                        storage.configure("poll-position", [status, n])
                    if (status, n) == ("open", 1):
                        break
        except Exception:
            print("Feed cycle failed")
        time.sleep(1800 if neon else 8)


def worker():
    global worker_check
    import continuity

    while True:
        try:
            # Ensure a running instance detects a suspended database even with no queued jobs.
            if (
                storage.url
                and time.time() >= continuity.EXPIRES
                and ".neon.tech" not in storage.url
            ):
                storage.query("select 1")
            for (cid,) in storage.ready_jobs(int(time.time())):
                guard = ws.keyed(cid)
                if guard.acquire(False):
                    try:
                        c = load(cid)
                        if c["state"] in ("Pending", "Stopped"):
                            if time.time() - c["events"][-1][0] > 120 and (
                                c["state"] == "Pending"
                                and c.get("rechecks", 0) < len(storage.recheck_delays)
                                or c["state"] == "Stopped"
                                and c.get("action") not in ("opt-out", "suppressed")
                            ):
                                recover(cid)
                        else:
                            tick(c)
                    except KeyError:
                        pass
                    finally:
                        guard.release()
            worker_check = time.monotonic()
        except Exception:
            print("Worker cycle failed")
        time.sleep(10)


retry_slots = threading.BoundedSemaphore(3)


def recover(cid):
    def run():
        try:
            with ws.keyed(cid):
                tick(load(cid))
        finally:
            retry_slots.release()

    if retry_slots.acquire(False):
        threading.Thread(target=run, daemon=True).start()


def chat_receipt(c, log):
    result = dict(messages=log, stopped=c["state"] == "Stopped")
    if c["state"] != "Resolved" or c.get("action") != "reattempt":
        return result
    demo = c["key"] == "demo"
    proof = "Simulation" if demo else "Verified"
    if not any(k == proof and v == "reattempt" for _, k, v in c["events"]):
        return result
    action, details = c.get("proposal") or (None, {})
    if action == "reattempt" and details.get("slot") in (
        "morning",
        "afternoon",
        "evening",
    ):
        result["booking"] = dict(
            day=details["date"],
            slot=details["slot"],
            demo=demo,
            stamp=c["done"],
            uid=storage.digest("calendar|" + c["id"])[:32],
        )
    return result


def route(path, b, auth, session=""):
    if path == "/audit":
        if env("ENABLE_EVAL") != "1":
            raise KeyError
        return ws.evidence(b["id"])
    if path == "/feed":
        if (
            env("SANDBOX_FEED") != "1"
            or not env("TMS_KEY")
            or env("TMS_KEY") != storage.setting("feed-key")
        ):
            return {"shipments": [], "last": None}
        rows = storage.scoped("desk", env("TMS_KEY"))
        return {
            "last": storage.setting("last-feed"),
            "count": len(rows),
            "shipments": [
                dict(
                    reference="…" + r["awb"][-5:],
                    brand=r["brand"],
                    reason=r["reason"],
                    state=r["state"],
                    language=r["lang"],
                )
                for r in sorted(
                    rows, key=lambda x: (x["created"], x["awb"]), reverse=True
                )[:20]
            ],
        }
    if path == "/webhook":
        return ingest(b, auth)
    base = "/api/eval/conversations"
    if path.startswith(base) and env("ENABLE_EVAL") != "1":
        raise KeyError
    if path == base:
        k, a = b["tms_api_key"], b["awb"]
        if (
            k in ("demo", env("TMS_KEY"), env("SANDBOX_FEED_KEY"))
            or not re.fullmatch("[A-Za-z0-9_-]{1,64}", a)
            or not re.fullmatch("[!-~]{1,512}", k)
        ):
            raise ValueError
        c = next(
            (
                x
                for x in storage.scoped("eval", k, a)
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
        if c["scope"] != "desk" or (
            c["key"] != (env("TMS_KEY") or "demo")
            and not (
                c.get("visitor") and c["key"] == "demo" and env("PUBLIC_DEMO") == "1"
            )
        ):
            raise KeyError
        if b.get("text"):
            turn(c, msg())
        log = [e for e in c["events"] if e[1] in ("Customer", "Rescue", "Desk")]
        if b.get("view") == "receipt":
            return chat_receipt(c, log)
        return log
    demo = env("PUBLIC_DEMO") == "1" and auth == "demo"
    if demo:
        if not re.fullmatch("[a-f0-9]{48}", session):
            raise PermissionError
        scope = hashlib.sha256(session.encode()).hexdigest()
        rows = [c for c in storage.related("visitor=?", (scope,)) if c["key"] == "demo"]
        if not rows and path == "/list":
            rows = bootstrap(scope)
    else:
        rows = [
            x
            for x in storage.scoped("desk", env("TMS_KEY") or "demo")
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
    if path in ("/brand", "/brand-save"):
        if not any(c["brand"] == b["brand"] for c in rows):
            raise PermissionError
        key = "demo" if demo else env("TMS_KEY") or "demo"
        visitor = scope if demo else ""
        if path == "/brand-save":
            if not demo and not secrets.compare_digest(auth, env("OPS_TOKEN", "")):
                raise PermissionError
            result = ws.update_brand(key, visitor, b)
            if demo:
                for x in rows:
                    if x["brand"] != b["brand"]:
                        continue
                    with ws.keyed(x["id"]):
                        current = load(x["id"])
                        if (
                            current["state"] == "Waiting"
                            and len(current["events"]) == 2
                        ):
                            current["lang"] = ws.languages[result["lang"]]
                            question = say(current, openers[current["reason"]])
                            if current["reason"] not in (
                                "CUSTOMER_REFUSED",
                                "COD_NOT_READY",
                            ):
                                question += say(
                                    current,
                                    addr
                                    if current["reason"] == "ADDRESS_ISSUE"
                                    else ask,
                                )
                            current["events"][1][2] = (
                                policy(current)["greeting"] + " · " + question
                            )
                            save(current)
            return result
        return storage.setting(ws.brand_key(key, visitor, b["brand"]), {})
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
                    "address_verified",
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
    if path != "/detail":
        save(c)
    return ws.visible(c["events"])


def bootstrap(visitor=None):
    if not visitor and (env("TMS_KEY") or env("PUBLIC_DEMO") == "1"):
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

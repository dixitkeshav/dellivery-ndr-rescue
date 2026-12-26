# Dellivery Rescue pilot

## Why the desk needs a faster first response

About 18% of COD orders fail on the first attempt. In Gurugram, 40 operators call customers from spreadsheets. They reach about 35%, sometimes after the courier has started the return. Each return costs the brand ₹150–200.

Customers need a quick way to correct an address or choose a delivery time in their language. Operators need the conversation, the courier record and a way to intervene. The operations lead needs to know whether more parcels actually arrive.

## Four-week scorecard

| Measure | Baseline | Target | How to measure |
|---|---|---|---|
| Return to origin | 31% | Below 24% | Returned shipments divided by all mature pilot shipments |
| Reattempt success | Not supplied | Above 70% | Delivered on retry divided by attempted retries |
| Median resolution | Not supplied | Under two hours | Median time from opening message to verified outcome |
| Time to first contact | Not supplied | Within 30 minutes | Time from failure to first outreach |

The TMS pilot lacks final delivery outcomes. The dashboard therefore reports a booking proxy. A rescue requires a verified reattempt. An address change alone leaves the case open. Divide rescues by recorded openers for the displayed rate. The simulation estimates savings at ₹175 per booking. Finance should track actual staff, messaging and infrastructure costs divided by confirmed recovered deliveries and investigate a cost above ₹10 each.

## What the pilot contains

The December 11–16 data contains 2,000 distinct COD shipments. The failure reasons are unreachable customer (757), address issue (462), later delivery requested (270), refusal (266) and cash unavailable (245). Language preferences are Hindi (675), English (452), Tamil (260) and missing (613). Start in the configured default and adapt to the reply.

The 300 labeled chats cover English (94), Hinglish (88), Hindi (69) and Tamil (49). They include 97 reattempts, 55 address fixes, 31 payment changes, 26 returns, 21 silent customers, 20 abusive messages, 18 unrelated questions, 17 requests for concessions and 15 opt-outs.

## Workflow and boundaries

1. Import failed deliveries. Ask a question specific to the reason.
2. Collect corrections across turns. Check PIN serviceability and scheduling rules. Ask for explicit confirmation before each change.
3. Read the shipment back before reporting success. After an address fix, ask for a slot. Hand unresolved cases to the desk.
4. Send one reminder after silence. Suppress outreach on STOP. Never infer a return from silence or abuse.

The pilot uses simulated customer chat and a sandbox courier API. Real WhatsApp dispatch, payments, voice and final delivery tracking are outside the tested workflow. Check delayed reminders, duplicate writes, disputed slots and privacy incidents daily.

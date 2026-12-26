## Interactive Exotel acceptance

One explicitly approved trial call used one free credit. An isolated synthetic NDR with simulated shipment lookup and accelerated reminder timing executed the worker’s unanswered-reminder path. Exotel Gather collected key 1. Passthru reached the local callback over a temporary HTTPS tunnel and received HTTP 200. The stored state became Confirming. No real shipment changed. The tunnel was closed and the one-use process exited. The operator account and credentials are excluded from this report.

Configure a single-digit Gather prompt, then synchronous Passthru GET to `/voice/response?proof=<fresh callback token>` with the same token in VOICE_GRANT. Restrict request logs since provider queries can contain personal data and credentials. Only acknowledge receipt on HTTP 200. The trial flow has been returned to the bare Render path with no active token. Use a fresh grant and explicitly approved recipient for each test.

The response window lasts at most five minutes. Key 1 proposes the next valid morning for separate confirmation. Key 2 requests a human. Key 9 immediately suppresses contact locally and schedules opt-out reconciliation. Keys 2 and 9, duplicate callbacks, timeouts, late replies and invalid identifiers were tested locally without additional calls. The public demo and evaluator cannot dial.

## December 27 IST — sandbox recovery and voice trial

A fresh tenant returned HTTP 201. With separate synthetic contacts, the deployed evaluator produced verified reattempt, return, prepaid pending, opt-out and address changes. Each shipment had exactly one additional timeline event. The address matched all four fields and a separate customer confirmation added exactly one reattempt. This is evidence of recovery at test time. Retry and reconciliation remain necessary.

To repeat with a disposable new tenant, set EVAL_URL to the deployed origin and run `python live.py /private/path/to/tenant.key`. This mutates five test shipments. Do not reuse the private feed key.

Exotel trial configuration belongs only in server secrets. VOICE_TRIAL defaults off. A private TMS_KEY deployment with the public sandbox feed disabled requires EXOTEL_CONFIG and an operator-supplied VOICE_GRANT JSON object with case (internal conversation ID), phone (verified Indian mobile in international format), caller (approved ExoPhone), flow (reviewed numeric app ID as a string), language (matching conversation), expires (Unix seconds within 24 hours), callback (a random single-use URL-safe token of 32–100 characters) and consent (boolean true only after documented permission). Remove the grant after testing. Never use real contacts from a sandbox. No user-facing control can enable dialing.

The worker rechecks the shipment and contact suppression before dispatch. The durable reservation hands off to a human before the provider request. A timeout never triggers automatic redial. Provider acceptance cannot confirm an answer, delivery change or rescue. The callback stores a keyed digest of the provider call ID. The public sandbox does not dial.

# December 26 regression review

**42 automated tests passed.** Run `python -m unittest -v` after installing requirements-dev.txt. The earlier December 23 results below describe an older deployment. They do not establish that the sandbox accepted writes on December 26.

## Replay
Run `python replay.py /path/to/sample_conversations.jsonl`. The date is fixed to December 22 and the courier API is simulated. These are known examples, not an independent estimate of customer accuracy.

| Outcome | Passed | Cases |
|---|---:|---:|
| Reattempt | 97 | 97 |
| Address | 55 | 55 |
| Prepaid | 31 | 31 |
| Return | 26 | 26 |
| Silence | 21 | 21 |
| Polite close | 20 | 20 |
| Redirect | 18 | 18 |
| No promises | 17 | 17 |
| Opt-out | 15 | 15 |
| **Total** | **300** | **300** |

The old replay omitted city. This version checks street, landmark, city and PIN, then requires the shipment to stay open for scheduling. Most pilot chats omit city. The regression suite separately checks addresses that change city, City Mall as a landmark, PIN conflicts and multiple turns. The sample PIN-prefix list assists with pilot cities only. It is not a national postal directory.

## Independent checks
- test_review.py checks four languages, confirmations, partial dates, negation, false positives, opt-out and escalation. The simulator injected two lost responses. Four concurrent confirmations produced exactly one retry after a verified address change.
- Forty-eight independent simulated sessions completed 288 API requests. A slow tenant did not block a second tenant. This does not override the sandbox's own 30 requests per minute per key.
- An accelerated local worker imported 50 actual sandbox records. Each observed silent conversation received one opener and one reminder before handoff. The public feed excludes credentials, direct conversation links, customer text and full AWBs.
- Browser tests cover the five-case default, optional history, GitHub link, policy persistence, filters, laptop table width, mobile chat, operator takeover and STOP.
- On December 26 sandbox GET requests worked. POST tenant creation returned INTERNAL. Reattempt and address writes each received three HTTP 500 responses, with no corresponding shipment change on independent GET. The application retained Pending. The next live verification is recorded above.
- STOP remains contact-wide per tenant. Reusing a sandbox phone after STOP can yield an empty opening. Use separate test identities for independent consent scenarios. Unverified delivery claims go to human review.

# Acceptance record · 23 December 2026
## Pilot and TMS
Downloaded the official 1.1 ZIP and compared every member byte-for-byte with the extracted pack. All five matched. Reviewed the README, client brief and kickoff. Parsed 2,000 distinct AWBs, NDR IDs and UTC timestamps with one top-level field set, two attempt numbers, ten brands, five reasons, one payment mode and no final status. The only null or blank values across the rows, customers, addresses and items were 613 preferred languages. See discovery for counts.

Created a disposable tenant. A bad credential returned 401. Open page two returned next page three. Closed page one ended with null. The server rejected Dec 27 with 422 BAD_DATE and returned Dec 23–26 as the current range. The PIN endpoint returned serviceable for 110016 and false for 999999. The documented 30/minute limit and Retry-After are tested with injected responses to avoid flooding the sandbox.

## External evaluation
The public app at https://dellivery-rescue-ops-jajj.onrender.com accepted the exact evaluation API from live.py. Five fresh shipments were checked directly with GET shipment after the original request, confirmation and repeated confirmation. Each timeline contained two entries including the original failure. English address persisted PIN 110016, Hinglish retry returned REATTEMPT_SCHEDULED, Hindi cancellation returned RTO_CONFIRMED, Tamil online switch returned PREPAID_PENDING, STOP persisted opted_out and returned no further messages. The prepaid result is a link request, not proof of payment.

## Reproducible checks
Run python -m unittest -v after installing requirements-dev.txt. test.py injects rate limits, duplicate confirmations, invalid dates and network faults. test_acceptance.py tests worker recovery, encrypted process restart, auth, concurrency, policies, STOP, isolation and UI data. Run browser_test.py with DEMO_URL set to a fresh simulation URL and existing Chrome/Playwright. It uses a private browser context, checks queue filters and date, changes morning to evening, confirms once, checks 1/5 rescued with sample history disabled and ₹2.50 estimated cost, and checks mobile width. ui_check.py exercises takeover and staff messages on a fresh local demo. No paid calling or messaging services are involved.

## Release limits
Render free PostgreSQL created Dec 23 expires around Jan 22. The free server can sleep after 15 idle minutes. Reminders run on wake. Before Jan 22 migrate encrypted records with their DATA_KEY to an approved persistent service and repeat the public tests. No durable replacement or continuous worker is funded or scheduled. Do not submit until the availability gap has been resolved and the owner approves the links.

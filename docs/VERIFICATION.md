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

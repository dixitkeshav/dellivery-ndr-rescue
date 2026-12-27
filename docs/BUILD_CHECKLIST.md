# Dellivery NDR Rescue — Build & Verification Tracker

**Status:** 74 of 74 have verification evidence. Competition review is pending.

**December 27 IST recovery check** — Fresh sandbox tenant creation and all five evaluator writes passed. Address correction was followed by one confirmed reattempt. See [verification](VERIFICATION.md).
**Deadline:** Sunday, 27 December 2026, 11:59 PM IST.  
**Submission:** Public GitHub repository created after 21 Dec 2026 00:00, live working deployment, 3-line product explanation, confirmation of README.md and ARCHITECTURE.md.  
**Rule:** Mark a task [x] only after testing or inspecting its actual deliverable. Record evidence (test, commit, URL, screenshot) beside completed items. A written plan is not implementation.

## P0 — Discovery & setup (M1: 10 points)
- [x] D01 Download and inspect entire pilot ZIP, including client brief and kickoff transcript. — [Pilot comparison and live probes](VERIFICATION.md), quota faults simulated
- [x] D02 Profile all 2,000 NDR rows: schemas, reason codes, languages, missing data, duplicates, timestamps, statuses. — [Pilot comparison and live probes](VERIFICATION.md), quota faults simulated
- [x] D03 Analyze 300 customer conversations; identify outcomes, language patterns, off-topic, abusive, STOP, ambiguities. — docs/discovery.md reviewed against brief, kickoff and replay
- [x] D04 Inspect live TMS API behavior; tenant creation, auth, pagination, limits, errors, allowed dates, response bodies. — [Pilot comparison and live probes](VERIFICATION.md), quota faults simulated
- [x] D05 Write `docs/discovery.md` (max 2 pages): personas/users, current workflow, scope/non-scope, constraints, assumptions, risks. — docs/discovery.md reviewed against brief, kickoff and replay
- [x] D06 Define measurable metrics and denominators: RTO %, reattempt success %, contacted, resolved, rescue %, time to resolve, cost/rescue. — docs/discovery.md reviewed against brief, kickoff and replay
- [x] D07 Create public GitHub repository *after* required unlock time, establish commits across build days. — [Public main](https://github.com/dixitkeshav/dellivery-ndr-rescue/commits/main) created Dec 23, commits Dec 22–23, known-key and credential signature scan
- [x] D08 Initialize monorepo, `.gitignore`, `.env.example`, linting, lockfiles, CI test command, secret handling. — Pinned requirements, Ruff and [passing GitHub CI](https://github.com/dixitkeshav/dellivery-ndr-rescue/actions/runs/51279214480)

## P1 — TMS integration (M2: 15 points)
- [x] T01 Create sandbox tenant safely; secure per-tenant API key. — live.py and unittest passed on sandbox, see evidence below
- [x] T02 Build typed API client for NDR lookup and shipment detail/timeline. — tms.Client, test_sync, test_pages, live.py readbacks
- [x] T03 Implement paginated open/closed NDR sync and AWB-specific lookup. — tms.Client, test_sync, test_pages, live.py readbacks
- [x] T04 Implement 30 req/min *per key* limiter and 429 Retry-After support. — test.py control, invalid, write, limit, retry and lost-response tests
- [x] T05 Implement bounded retries with exponential backoff/jitter for 5xx/transient network failures. — test.py control, invalid, write, limit, retry and lost-response tests
- [x] T06 Implement webhook ingestion/authentication where possible, deduplication, and polling fallback. — test_duplicate_hook_scope and test_sync, normalized webhook with token tested locally, no live callback registration
- [x] T07 Implement and test address update, reattempt, prepaid, RTO, opt-out actions. — live.py and unittest passed on sandbox, see evidence below
- [x] T08 Add deterministic idempotency keys and durable intent ledger; retry identical request with same key. — test.py control, invalid, write, limit, retry and lost-response tests
- [x] T09 Handle ambiguous timeout after successful write using read-after-write reconciliation. — test.py control, invalid, write, limit, retry and lost-response tests
- [x] T10 Test pagination, 429/500, timeouts, duplicate events, conflicting actions, and no duplicate reschedules. — test_retry, test_pages, test_concurrent, test_duplicate_hook_scope, live.py repeated confirmations

## P2 — Agent & customer experience (M3: 20 points)
- [x] A01 Define typed conversation state machine by NDR reason and terminal outcome. — Conversation type, test_openers, test_policy, test_languages and 300-template replay
- [x] A02 Correct first message for unreachable, incorrect address, refused, not ordered, unavailable, payment issue as present in dataset. — replay.py and opener inspection, four language templates
- [x] A03 English/Hindi/Hinglish/Tamil intent recognition and consistent reply language. — replay.py and opener inspection, four language templates
- [x] A04 Structured extraction for dates, slots, line1, landmark, city, pincode, prepaid request, refusal, escalation. — Conversation type, test_openers, test_policy, test_languages and 300-template replay
- [x] A05 Strict policy validation for TMS allowed dates/slots, allowed actions, pincode format and serviceability. — test_policy, test_sunday, test_invalid and live PIN checks
- [x] A06 Require clear customer confirmation before consequential TMS updates; handle corrections and ambiguous answers. — test.py control, invalid, write, limit, retry and lost-response tests
- [x] A07 State-based agent responses to successful write, failed write, pending/uncertain write and human takeover. — test_recovery, test_control, ui_check.py and external readback
- [x] A08 One reminder after no response; persistent scheduler, due-time configuration and no duplicate reminder. — test.py control, invalid, write, limit, retry and lost-response tests
- [x] A09 Close politely on refusal, abuse, off-topic; STOP immediately opts out and blocks future outreach. — test_eval_isolation, test_contact_suppression, test_languages and refusal/redirect replay
- [x] A10 Build functional WhatsApp-style customer web chat and shareable demo entry path. — Chrome ui_check.py passed including 390px chat
- [x] A11 Verify conversation state persists across requests, worker restarts and concurrent messages. — test_restart, test_concurrent, test_rehearsal

## P3 — TMS write-back & timeline (M4: 15 points)
- [x] W01 Reattempt writes correct date/slot/note and confirms only when committed/verified. — live.py and unittest passed on sandbox, see evidence below
- [x] W02 Corrected address writes required fields, with pincode checks. — live.py and unittest passed on sandbox, see evidence below
- [x] W03 Prepaid updates only when permitted/explicitly requested. — live.py and unittest passed on sandbox, see evidence below
- [x] W04 Refusal/RTO handling follows customer intent, brand policy and sandbox contract. — test_policy, replay and public Hindi RTO readback
- [x] W05 Opt-out and write failures appear in auditable timeline. — test.py control, invalid, write, limit, retry and lost-response tests
- [x] W06 Store per-shipment event timeline: incoming NDR, messages, confirmation, action intent, attempts, TMS result, operator actions. — test_concurrent, test_recovery, test_stop_failure, browser_test.py and ui_check.py
- [x] W07 Support idempotency under duplicate customer messages, retries and ambiguous successful writes. — live.py and unittest passed on sandbox, see evidence below

## P4 — Ops console (M5: 15 points)
- [x] O01 Live list of NDRs with status/reason/brand/language/date filters and search by AWB. — browser_test.py checked live filters, 1 resolved and 20% rescued
- [x] O02 Shipment detail screen and conversation transcript. — Chrome ui_check.py passed including 390px chat
- [x] O03 Full event timeline, TMS outcome state, errors and recovery actions. — test_concurrent, test_recovery, test_stop_failure, browser_test.py and ui_check.py
- [x] O04 Human takeover: pause AI replies/actions; allow staff replies and control return. — Chrome ui_check.py passed including 390px chat
- [x] O05 KPIs contacted, resolved, rescued %, time to resolve with explicit calculation rules. — browser_test.py checked live filters, 1 resolved and 20% rescued
- [x] O06 Operator authentication and tenant/brand isolation for PII and actions. — test_visitors, test_duplicate_hook_scope and test_eval_isolation
- [x] O07 Verify real-time refresh and mobile-friendly usability on test shipments. — Chrome ui_check.py passed including 390px chat

## P5 — Safety (M6: 10 points)
- [x] S01 Mask/redact customer PII in prompts, observability events, and logs; use safe references or tokenization. — test_log_privacy, test_languages, encrypted restart, no model or raw payload logs
- [x] S02 Prevent promises of refunds, discounts or unsupported delivery guarantees. — test_languages, test_invalid, policy allowlist, 17 no-promise fixtures
- [x] S03 STOP/opt-out immediately persisted, written to TMS and enforced before future messages. — test_stop_failure, test_contact_suppression, test_remote_suppression and public STOP readback
- [x] S04 Resist prompt injection/off-topic content; allowlisted tools and validated arguments. — test_languages, test_invalid, policy allowlist, 17 no-promise fixtures
- [x] S05 Tenant isolation, key security, input validation, rate protection and secure webhook ingestion. — test_http, test_restart, test_eval_isolation, test_duplicate_hook_scope and test_visitors
- [x] S06 Test hostile/abusive and sensitive-information conversations in all languages. — test_languages, test_invalid, policy allowlist, 17 no-promise fixtures

## P6 — Evaluation compatibility & testing (engineering: 15 points)
- [x] E01 Implement `POST /api/eval/conversations` accepting `{"awb","tms_api_key"}`. — live.py and unittest passed on sandbox, see evidence below
- [x] E02 Return exactly required shape `{"conversation_id","messages":[{"text":"..."}]}`. — live.py and unittest passed on sandbox, see evidence below
- [x] E03 Implement `POST /api/eval/conversations/{id}/messages` accepting `{"text"}`. — live.py and unittest passed on sandbox, see evidence below
- [x] E04 Reply only after agent actions and TMS write-back/reconciliation are finished (or return a safe explicit non-success state). — live.py and unittest passed on sandbox, see evidence below
- [x] E05 Gate eval endpoints via deployment env flag, without relying on interactive login. — live.py and unittest passed on sandbox, see evidence below
- [x] E06 Ensure evaluator-supplied key used only for that conversation/tenant; never logged or sent to model. — test_http, test_restart, test_eval_isolation, test_duplicate_hook_scope and test_visitors
- [x] E07 Unit tests for state transitions, multilingual extraction, policies, refusal, STOP and reminders. — test.py and test_acceptance.py
- [x] E08 Integration tests with sandbox + simulated 429, 500, timeout-after-success, pagination and repeated requests. — live.py and unittest passed on sandbox, see evidence below
- [x] E09 End-to-end evaluation of workflows including TMS state after user responses. — live.py and unittest passed on sandbox, see evidence below
- [x] E10 Add replay harness for 300 sample conversations and outcome-accuracy report (good-to-have G1). — replay.py and opener inspection, four language templates

## P7 — Deployment, docs, submission (engineering: 15 points)
- [x] P01 Deploy frontend/backend/database and scheduled worker; configure secrets server-side. — [Render health](https://dellivery-rescue-ops-jajj.onrender.com/health) returned ok and worker true, encrypted PostgreSQL roundtrip, sleeps when idle
- [x] P02 Verify external evaluator can call production endpoints and sandbox TMS is reachable. — [Public API checks](VERIFICATION.md) via live.py with five sandbox readbacks
- [x] P03 Fresh Chrome, demo access, responsive views, health and evaluator checks passed. [Expiry rehearsal](MIGRATION.md) covers the January 31 evaluation window with temporary sessions.
- [x] P04 `README.md`: architecture overview, local setup, env example, test logins, feature status and AI usage log. — README.md and ARCHITECTURE.md reviewed
- [x] P05 `ARCHITECTURE.md`: diagram, data model, workflows, trade-offs and reliability design. — README.md and ARCHITECTURE.md reviewed
- [x] P06 `docs/discovery.md` remains within 2 pages and aligns with implementation. — docs/discovery.md reviewed against brief, kickoff and replay
- [x] P07 Public repo with appropriate creation time, meaningful commits across days, no secrets in repo **or history**. — [Public main](https://github.com/dixitkeshav/dellivery-ndr-rescue/commits/main) created Dec 23, commits Dec 22–23, known-key and credential signature scan
- [x] P08 Write and rehearse 3-line submission, incorrect-reschedule role play, scope trade-offs, week-1 metrics. — [Walkthrough](submission.md), browser_test.py and test_rehearsal
- [x] P09 Submit repo URL + live URL + 3-line explanation before deadline (links lock on submission).

## P8 — Optional after core success (G2, bonus +30 possible)
- [x] B01 Per-brand tone, languages and allowed actions (G2). — test_policy covers custom greeting, configured language and blocked return
- [x] B02 Serviceability check with TMS pincode endpoint (bonus). — test_invalid and sandbox serviceability checks for 110016 and 999999
- [x] B03 Native Hindi and Tamil script responses (bonus). — replay.py and opener inspection, four language templates
- [x] B04 ₹ cost per rescued shipment using disclosed assumptions (G1). — browser_test.py verified ₹2.50 for five contacts with one rescue under ₹0.50/contact assumption
- [x] B05 Optional outbound voice flow for customers who don't reply, with consent/opt-out protections (bonus).
- [x] B06 Customer calendar export after confirmed reattempt. Receipt unit test and mobile download in browser_test.py passed.

## Completion log
| Date (IST) | Task ID(s) | Evidence: test/commit/URL | Verified by | Notes |
|---|---|---|---|---|
| 2026-12-22 | Pilot | Local extracted v1.1, 2000 unique AWBs, 300 replay checks passed | Codex | Original archive integrity unverified |
| 2026-12-22 | Sandbox | live.py five distinct AWBs, each with two timeline events including original failure | Codex | REATTEMPT_SCHEDULED, RTO_CONFIRMED, PREPAID_PENDING, opted_out true, PIN 110016 |
| 2026-12-22 | Desk | ui_check.py and nine unittests | Codex | Local Chrome, simulated demo |
| 2026-12-23 | 36 additional checks | 25 local tests, 300 simulated templates, public Chrome and sandbox tests | Codex | See VERIFICATION.md |

## Remaining gates
- P03 passed fresh-browser and responsive checks. Render reports expiry January 22 at 07:38 UTC. The tested fallback allows new public test sessions after expiry. Existing sessions and stored history will be unavailable if Render suspends the database. No records have been transferred to Neon.
- P09 verified on India AI Open, 27 December 2026 at 12:42 PM IST. The portal confirmed submission and locked both links. The required walkthrough opens after review.
- B05 passed one consented Exotel call on an isolated synthetic shipment. Key 1 returned Confirming via the live callback. See docs/VERIFICATION.md and test_voice.py for opt-out and no-redial tests.
- B06 export omits addresses, tracking numbers and phone numbers. Simulated appointments carry a demo label.

## Architecture decision
See ../ARCHITECTURE.md. Waitress and encrypted PostgreSQL replace the proposed framework stack. Open items retain original acceptance criteria even where partially implemented.

# Dellivery NDR Rescue — Build & Verification Tracker

**Status:** Planning only. No implementation tasks marked complete.  
**Deadline:** Sunday, 27 December 2026, 11:59 PM IST.  
**Submission:** Public GitHub repository created after 21 Dec 2026 00:00, live working deployment, 3-line product explanation, confirmation of README.md and ARCHITECTURE.md.  
**Rule:** Mark a task [x] only after testing or inspecting its actual deliverable. Record evidence (test, commit, URL, screenshot) beside completed items. A written plan is not implementation.

## P0 — Discovery & setup (M1: 10 points)
- [ ] D01 Download and inspect entire pilot ZIP, including client brief and kickoff transcript.
- [ ] D02 Profile all 2,000 NDR rows: schemas, reason codes, languages, missing data, duplicates, timestamps, statuses.
- [ ] D03 Analyze 300 customer conversations; identify outcomes, language patterns, off-topic, abusive, STOP, ambiguities.
- [ ] D04 Inspect live TMS API behavior; tenant creation, auth, pagination, limits, errors, allowed dates, response bodies.
- [ ] D05 Write `docs/discovery.md` (max 2 pages): personas/users, current workflow, scope/non-scope, constraints, assumptions, risks.
- [ ] D06 Define measurable metrics and denominators: RTO %, reattempt success %, contacted, resolved, rescue %, time to resolve, cost/rescue.
- [ ] D07 Create public GitHub repository *after* required unlock time, establish commits across build days.
- [ ] D08 Initialize monorepo, `.gitignore`, `.env.example`, linting, lockfiles, CI test command, secret handling.

## P1 — TMS integration (M2: 15 points)
- [ ] T01 Create sandbox tenant safely; secure per-tenant API key.
- [ ] T02 Build typed API client for NDR lookup and shipment detail/timeline.
- [ ] T03 Implement paginated open/closed NDR sync and AWB-specific lookup.
- [ ] T04 Implement 30 req/min *per key* limiter and 429 Retry-After support.
- [ ] T05 Implement bounded retries with exponential backoff/jitter for 5xx/transient network failures.
- [ ] T06 Implement webhook ingestion/authentication where possible, deduplication, and polling fallback.
- [ ] T07 Implement and test address update, reattempt, prepaid, RTO, opt-out actions.
- [ ] T08 Add deterministic idempotency keys and durable intent ledger; retry identical request with same key.
- [ ] T09 Handle ambiguous timeout after successful write using read-after-write reconciliation.
- [ ] T10 Test pagination, 429/500, timeouts, duplicate events, conflicting actions, and no duplicate reschedules.

## P2 — Agent & customer experience (M3: 20 points)
- [ ] A01 Define typed conversation state machine by NDR reason and terminal outcome.
- [ ] A02 Correct first message for unreachable, incorrect address, refused, not ordered, unavailable, payment issue as present in dataset.
- [ ] A03 English/Hindi/Hinglish/Tamil intent recognition and consistent reply language.
- [ ] A04 Structured extraction for dates, slots, line1, landmark, city, pincode, prepaid request, refusal, escalation.
- [ ] A05 Strict policy validation for TMS allowed dates/slots, allowed actions, pincode format and serviceability.
- [ ] A06 Require clear customer confirmation before consequential TMS updates; handle corrections and ambiguous answers.
- [ ] A07 State-based agent responses to successful write, failed write, pending/uncertain write and human takeover.
- [ ] A08 One reminder after no response; persistent scheduler, due-time configuration and no duplicate reminder.
- [ ] A09 Close politely on refusal, abuse, off-topic; STOP immediately opts out and blocks future outreach.
- [ ] A10 Build functional WhatsApp-style customer web chat and shareable demo entry path.
- [ ] A11 Verify conversation state persists across requests, worker restarts and concurrent messages.

## P3 — TMS write-back & timeline (M4: 15 points)
- [ ] W01 Reattempt writes correct date/slot/note and confirms only when committed/verified.
- [ ] W02 Corrected address writes required fields, with pincode checks.
- [ ] W03 Prepaid updates only when permitted/explicitly requested.
- [ ] W04 Refusal/RTO handling follows customer intent, brand policy and sandbox contract.
- [ ] W05 Opt-out and write failures appear in auditable timeline.
- [ ] W06 Store per-shipment event timeline: incoming NDR, messages, confirmation, action intent, attempts, TMS result, operator actions.
- [ ] W07 Support idempotency under duplicate customer messages, retries and ambiguous successful writes.

## P4 — Ops console (M5: 15 points)
- [ ] O01 Live list of NDRs with status/reason/brand/language/date filters and search by AWB.
- [ ] O02 Shipment detail screen and conversation transcript.
- [ ] O03 Full event timeline, TMS outcome state, errors and recovery actions.
- [ ] O04 Human takeover: pause AI replies/actions; allow staff replies and control return.
- [ ] O05 KPIs contacted, resolved, rescued %, time to resolve with explicit calculation rules.
- [ ] O06 Operator authentication and tenant/brand isolation for PII and actions.
- [ ] O07 Verify real-time refresh and mobile-friendly usability on test shipments.

## P5 — Safety (M6: 10 points)
- [ ] S01 Mask/redact customer PII in prompts, observability events, and logs; use safe references or tokenization.
- [ ] S02 Prevent promises of refunds, discounts or unsupported delivery guarantees.
- [ ] S03 STOP/opt-out immediately persisted, written to TMS and enforced before future messages.
- [ ] S04 Resist prompt injection/off-topic content; allowlisted tools and validated arguments.
- [ ] S05 Tenant isolation, key security, input validation, rate protection and secure webhook ingestion.
- [ ] S06 Test hostile/abusive and sensitive-information conversations in all languages.

## P6 — Evaluation compatibility & testing (engineering: 15 points)
- [ ] E01 Implement `POST /api/eval/conversations` accepting `{"awb","tms_api_key"}`.
- [ ] E02 Return exactly required shape `{"conversation_id","messages":[{"text":"..."}]}`.
- [ ] E03 Implement `POST /api/eval/conversations/{id}/messages` accepting `{"text"}`.
- [ ] E04 Reply only after agent actions and TMS write-back/reconciliation are finished (or return a safe explicit non-success state).
- [ ] E05 Gate eval endpoints via deployment env flag, without relying on interactive login.
- [ ] E06 Ensure evaluator-supplied key used only for that conversation/tenant; never logged or sent to model.
- [ ] E07 Unit tests for state transitions, multilingual extraction, policies, refusal, STOP and reminders.
- [ ] E08 Integration tests with sandbox + simulated 429, 500, timeout-after-success, pagination and repeated requests.
- [ ] E09 End-to-end evaluation of workflows including TMS state after user responses.
- [ ] E10 Add replay harness for 300 sample conversations and outcome-accuracy report (good-to-have G1).

## P7 — Deployment, docs, submission (engineering: 15 points)
- [ ] P01 Deploy frontend/backend/database and scheduled worker; configure secrets server-side.
- [ ] P02 Verify external evaluator can call production endpoints and sandbox TMS is reachable.
- [ ] P03 Verify live link in incognito, responsiveness, test credentials and uptime strategy through 31 January.
- [ ] P04 `README.md`: architecture overview, local setup, env example, test logins, feature status and AI usage log.
- [ ] P05 `ARCHITECTURE.md`: diagram, data model, workflows, trade-offs and reliability design.
- [ ] P06 `docs/discovery.md` remains within 2 pages and aligns with implementation.
- [ ] P07 Public repo with appropriate creation time, meaningful commits across days, no secrets in repo **or history**.
- [ ] P08 Write and rehearse 3-line submission, incorrect-reschedule role play, scope trade-offs, week-1 metrics.
- [ ] P09 Submit repo URL + live URL + 3-line explanation before deadline (links lock on submission).

## P8 — Optional after core success (G2, bonus +30 possible)
- [ ] B01 Per-brand tone, languages and allowed actions (G2).
- [ ] B02 Serviceability check with TMS pincode endpoint (bonus).
- [ ] B03 Native Hindi and Tamil script responses (bonus).
- [ ] B04 ₹ cost per rescued shipment using disclosed assumptions (G1).
- [ ] B05 Optional outbound voice flow for customers who don't reply, with consent/opt-out protections (bonus).
- [ ] B06 Further product differentiators; decide only after mandatory acceptance tests pass.

## Completion log
| Date (IST) | Task ID(s) | Evidence: test/commit/URL | Verified by | Notes |
|---|---|---|---|---|

## Architecture decision record (proposed, not implemented)
- **Monorepo:** `frontend/` Next.js, `backend/` FastAPI, `docs/`, `scripts/`, root docs.
- **Agent:** explicit state machine with multilingual LLM extraction, deterministic policy decisions, typed TMS tools; LangGraph optional implementation detail.
- **Persistence:** PostgreSQL tables for brands, NDRs/shipments, conversations, messages, action intents, events, reminder jobs.
- **TMS integration:** shared per-tenant rate limiting, stable write keys, durable action state, read-after-write reconcile.
- **Frontend:** customer chat + authenticated operator dashboard.
- **Deployment:** frontend + backend + persistent database + always-running/scheduled worker.
- **Acceptance gate:** exact eval endpoints, reproducible tests, live TMS mutations, no duplicate business actions.

**Verification caveat:** Live API root was inspected on 22 Dec; pilot ZIP could not be retrieved in this environment, so field-level schemas, exact NDR reasons and conversation edge cases remain unverified until data inspection.

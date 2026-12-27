# Rescue architecture

Keshav Dixit planned the project and designed the end-to-end architecture, from the first failed delivery event through customer confirmation, TMS verification and operator review. Codex assisted with [implementation and testing](README.md#ai-usage).

```
Customer capability link ─┐
Operator token ───────────┼─ Waitress → route → policy → confirmed intent → TMS
Eval conversation ID ─────┘                ↕                 ↓                ↓
                                    encrypted snapshots ← timeline ← readback
                                           ↑
                       reminder, reconciliation and polling thread
```
## Operating model
One Waitress instance serializes access to each conversation with a bounded pool of locks. A short database lock protects the shared connection. TMS waits occur outside that lock. A separate per-key budget respects the courier quota. SQLite supports local testing. Render uses PostgreSQL over its internal network. The chats table maps random identifiers to Fernet-encrypted snapshots. A snapshot includes a tenant credential, AWB, brand, language, proposed action, state, timestamps, reminder state and ordered events. DATA_KEY is independent of the database. Replacing it without migrating the records makes the old rows unreadable. No credentials are needed by the browser except its operator token or customer capability. Public demo sessions generate separate visitor tokens. Do not share chat links outside the intended participant.

## Write path
An NDR opens a localized conversation. Recognition proposes allowlisted changes. Confirmation, serviceability, brand and IST scheduling rules precede a durable intent. Retries use the same deterministic key. Shipment detail verifies the actual change. A definitive rejection is distinct from an unknown result. Pending actions receive up to two delayed recovery cycles and allow manual retry. STOP persists local suppression before the remote write and retries unverified opt-outs. The operator can suspend automated replies. A silent conversation gets one reminder then handoff.
The desk cycles open and closed pages when TMS_KEY is set. The optional webhook consumes a normalized AWB hint with X-Webhook-Token and refetches the canonical record. Sandbox delivery of authenticated callbacks is unverified. Polling remains the fallback. Evaluation uses the caller's key for direct lookup and never joins the operator queue.

## Boundaries
The public deployment exposes isolated simulations, a redacted sandbox feed and evaluator-key writes. The audit view requires a private conversation ID. It returns only event categories, times and action metadata. A private live desk needs TMS_KEY. Local classification and rules can miss novel language. An indexed job table persists reminder and reconciliation deadlines. An encrypted settings table stores per-visitor or desk policies. Short database transactions share a single connection. The bounded thread and lock pools can still saturate under load. Multiple replicas require shared throttling, row locking, uniqueness constraints and job leases. Production would also require per-person access management, retention, contact-wide consent and independent audit storage. No actual WhatsApp delivery or courier confirmation is implied. See docs/MIGRATION.md for the free-service cutover plan.
When a phone is available, a tenant-specific keyed contact identifier suppresses later outreach to the same Indian number. Records without a phone are protected at shipment scope.

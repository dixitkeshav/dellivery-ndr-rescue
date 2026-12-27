# Submission package

[Public repository](https://github.com/dixitkeshav/dellivery-ndr-rescue) · [Live app](https://dellivery-rescue-ops-jajj.onrender.com/) · [README](../README.md) · [Architecture](../ARCHITECTURE.md)

## Three-line description

Dellivery Rescue handles failed deliveries in English, Hindi, Hinglish and Tamil.<br>
It confirms customer changes and verifies each update against the TMS.<br>
Operators can review conversations, take over and reconcile unverified updates.

## Project roles

Keshav Dixit led project planning and designed the end-to-end architecture. The [AI usage disclosure](../README.md#ai-usage) covers Codex’s work on implementation, design support, testing, documentation and deployment.

## Walkthrough
Request tomorrow morning and change to tomorrow evening before saying yes. Verify only the second slot appears in the courier timeline. For a previously committed incorrect slot, take over and escalate to dispatch before attempting further changes. In week one review the 30-minute contact target, unverified writes, duplicate bookings, opt-outs and resolution time daily. Track actual delivery and cost separately from accepted requests.

## Rehearsal evidence
In the Chrome rehearsal, the customer replaced tomorrow morning with tomorrow evening. The final prompt showed evening. The timeline showed one confirmation. In the concurrent test, three identical confirmations produced one outbound write and readback verified evening. If the customer disputes an already confirmed retry, review the courier record and pause automation before dispatch intervenes. Prioritize avoiding a duplicate booking over speed. The team accepts a local rules engine and human fallback for the pilot to avoid forwarding addresses to an external model.

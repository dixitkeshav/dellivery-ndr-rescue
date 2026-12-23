# Draft
Dellivery Rescue helps customers fix failed deliveries in English, Hinglish, Hindi and Tamil.
It confirms a proposed change and checks the shipment after writing to the TMS.
Operators can review the conversation and take control from the queue.

## Walkthrough
Request tomorrow morning and change to tomorrow evening before saying yes. Verify only the second slot appears in the courier timeline. For a previously committed incorrect slot, take over and escalate to dispatch before attempting further changes. In week one review the 30-minute contact target, unverified writes, duplicate bookings, opt-outs and resolution time daily. Track actual delivery and cost separately from accepted requests.

## Rehearsal evidence
In the Chrome rehearsal, the customer replaced tomorrow morning with tomorrow evening. The final prompt showed evening. The timeline showed one confirmation. In the concurrent test, three identical confirmations produced one outbound write and readback verified evening. If the customer disputes an already confirmed retry, review the courier record and pause automation before dispatch intervenes. Prioritize avoiding a duplicate booking over speed. The team accepts a local rules engine and human fallback for the pilot to avoid forwarding addresses to an external model.

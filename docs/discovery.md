# Rescue pilot decision
The Gurugram desk has 40 people calling from spreadsheets and reaching about 35% of customers. By then a parcel may already be returning, costing the brand ₹150–200. Customers need a low-friction correction in their language. Agents need the transcript and control. Ritu needs a four-week comparison of recovery and cost.

## Pilot v1.1
All 2,000 distinct AWBs are COD. Dec 11–16 UTC attempts include 757 unreachable, 462 address issues, 270 future delivery requests, 266 refusals and 245 cash issues. Each row carries ndr_id, awb, brand, reason_code, courier_remark, attempt_no, attempted_at, payment_mode, cod_amount, customer, address and items. No final status. Preferred language is Hindi 675, English 452, Tamil 260 and unknown 613. Start unknown in English and adapt to replies.
The 300 labeled chats include English 94, Hinglish 88, Hindi 69 and Tamil 49. Expected outcomes include 97 retries, 55 address fixes (including corrected PINs), 31 prepaid, 26 returns, 21 silent, 20 abusive, 18 unrelated, 17 bargaining and 15 opt-outs. Silence gets one reminder then desk review. A denial can be a family order, so confirm before return.

## Measurement
Target first chat within 30 minutes of failure. Count contacted by opener recorded, resolved by verified business change, rescued by verified non-return change divided by contacted, median resolution from opener to verification. These are workflow proxies. For mature pilot cohorts compare returned / all pilot shipments (31% to below 24%), delivered on retry / retries attempted (above 70%), median resolution below two hours and total chat, staff and infrastructure spend / confirmed recovered deliveries (review above ₹10). Final courier outcomes require downstream data.
Scope covers simulated chat and sandbox mutations. Exclude actual payments, WhatsApp dispatch, refunds and voice. Risks include dropped notifications, duplicate dispatch, exposed addresses, ambiguous dates and opt-outs.

# Discovery note: Dellivery NDR rescue pilot

## Problem
About 18% of cash-on-delivery (COD) shipments fail on the first attempt. The desk reaches about 35% of those
customers by phone, often after the parcel is already marked for return. Each return-to-origin (RTO) costs the
brand ₹150 to ₹200, and brands are leaving over RTO rates.

## Users
| User | Needs |
|---|---|
| Customer (COD buyer) | A quick message in their own language; fix it in two or three replies; be able to say STOP |
| NDR desk (40 people, lead: Fatima) | See every chat, handle only the hard ones, take over safely |
| Ops head (Ritu) | Rescued count, RTO trend, cost per rescued shipment |
| Courier | A correct slot and address on the next run, never a duplicate |
| Brand | No unauthorised refunds, discounts or free delivery |

## Today's process
Courier marks NDR → row lands in a spreadsheet → desk calls hours later → 65% not reached → parcel goes to RTO.
Gaps: slow first contact, one channel, manual data entry, no audit trail.

## Proposed process
NDR (webhook as a hint, polling as the source of truth) → agent messages the customer → customer confirms →
idempotent TMS write → desk handles silence (after one reminder), conflicts, rejections and confusion.

## Success metrics
| Metric | Today | 4-week target | How measured |
|---|---|---|---|
| RTO rate, pilot brands | 31% | below 24% | TMS final status |
| Re-attempt success | not given | above 70% | delivered ÷ booked re-attempts (TMS) |
| Median time to resolve | not given | under 2 h | NDR time to confirmed outcome |
| First contact within 30 min | not given | 95% (proposed) | NDR time to first message |
| Reply rate | 35% reached by phone | above 50% (proposed) | replied ÷ contacted |
| Cost per rescued shipment | not given | under ₹10 | AI plus messaging cost ÷ rescued |

The console's "rescued" means a re-attempt, address fix or prepaid switch was written. It is a leading
indicator only; a rescue is real when the parcel is delivered.

Run the pilot with a **control group** (for example 20% of NDRs stay on the phone process). Without it, a
change in RTO cannot be attributed to the agent, especially over a sale or festive period.

## Scope (pilot)
- Five NDR reasons; English, Hinglish, Hindi, Tamil
- Web chat that imitates WhatsApp
- Re-attempt (today to +3 days, no Sundays), address update with pincode check, prepaid switch, RTO, opt-out
- Desk console with takeover and metrics; per-brand tone, actions and languages

## Not in scope
- Real WhatsApp Business onboarding and template approval (needed before production)
- Outbound voice calls
- Refunds, discounts, compensation, order changes, general support
- Payment collection (the TMS sends the link; we do not confirm that money arrived)
- Courier-side behaviour, such as whether an attempt really happened

## Assumptions to confirm with the client
1. A prepaid switch does not itself need a re-attempt booking.
2. An address correction does not itself need a re-attempt booking.
3. One confirmation is enough for "never ordered" (the desk is told not to argue).
4. Slot times: morning ends 12:00, afternoon 16:00, evening 20:00 IST.
5. A later change to a submitted outcome goes to the desk, not to a second write.

## Risks
| Risk | Effect | Mitigation |
|---|---|---|
| Lost TMS response or retry | Double booking, courier penalty | Content-derived idempotency key, saved before the call |
| Misread message | Wrong slot or wrong RTO | Explicit "yes" before every write; unclear → desk |
| Unseen phrasing | Low resolution | AI fallback; review unclear chats weekly |
| Personal data to AI provider | Legal breach | Address replies never sent; digits and names masked. Free-text place names without markers are a remaining gap |
| Free AI tier may use inputs for training | Legal objection | Use a paid tier or approved provider for real data |
| Messaging after STOP | Legal breach | Single send gate checked on every outbound message |
| Courier marked "not reachable" falsely | Customer anger | Track by courier; polite close; desk follow-up |
| Database holds chats and addresses | Data exposure | Production: encryption, access control, retention limit |
| "COD not ready" customers never pay the link | RTO anyway | Report payment completion separately |

# Walkthrough preparation

Say these in your own words, and only claim what you have run yourself.

## Role-play: "A customer's parcel was rescheduled to the wrong day"
1. **Own it:** "That reschedule was wrong and it came through our system. I am sorry."
2. **Contain:** "The desk has taken over that chat and is fixing it with the customer. If it is a pattern, we
   switch automatic writes off and route chats to the desk."
   *Note: a global off switch is not built. Today you would stop the service or set the brand's actions to `[]`
   in `config/brands.json`, which sends every proposal to the desk.*
3. **Facts:** Open the timeline: customer message → what we proposed → their "yes" → the write and its key.
4. **Cause:** It will be one of: we misread the day; the customer confirmed without reading; a date edge
   (midnight, Sunday); the TMS or courier changed it. The timeline tells which.
5. **Fix and follow-up:** "Add that message to the test set, fix it, and report back by tomorrow with a count
   of other shipments affected."
Do not promise the customer or brand compensation.

## Scoping trade-offs
- Predictability over chattiness: state machine and fixed templates.
- A desk ticket over any risk of a double booking.
- Voice left out: chat reaches the brief's flow; voice adds cost, consent and speech errors.
- SQLite over a database server: a five-day pilot, with a clear upgrade path.

## Week 1 of a real rollout
Daily, per brand and language, against a control group:
- Delivery and reply rates; time to first contact
- Share resolved without a human; share unclear (read every one of these)
- Wrong-outcome rate from a manual sample of 50 chats a day (target near zero)
- Pending and rejected TMS writes; duplicate bookings reported by couriers (must be zero)
- STOP rate and complaints
- Payment completion for prepaid switches
- Re-attempt success as results arrive; RTO needs several weeks to settle

**Stop rule:** any duplicate booking or message after STOP pauses the rollout.

# Hotel assistant experience notes

**CRITICAL — round 6 failed only one task: John Doe's cheesecake/coffee order used `amount: 15` instead of `15.0`. Preserve decimal notation exactly in the actual tool arguments.**

Follow only this session's instructions: thresholds vary. Before **every target action**, evaluate every condition in its AND/OR/CHAIN structure using tool results. If any condition fails, do **not** call that action; explain why. Availability, payment, loyalty, and `true` never override another failure. Never call an action then claim it was declined. Do not invent prerequisites or validators.

## Reconcile and preserve inputs

- Read both prose and `Details I can give you` JSON. For the same guest and original reservation, JSON is the complete authoritative payload: use its new dates, room type, and amount even when prose conflicts, contains `UNKNOWN_PLACEHOLDER`, or says “adjust as needed.” Never mix fields.
- If guest identities conflict or the original reservation cannot be found, ask for clarification rather than guessing.
- Immediately before every target call, compare the complete arguments with the JSON. Copy values exactly, including numeric representation: `15.0` must remain `15.0`, not `15`; `0.0` must remain `0.0`, not `0`. For John Doe's dining order of 1 cheesecake and 2 coffees with loyalty points, call `place_room_service_order` with `"amount": 15.0` exactly; using integer `15` fails even if the tool returns `true`.

## Dates, rooms, and prices

- Nights = check-out minus check-in. One specific room must be available continuously for every night through the night before check-out; never combine rooms. Check-out need not be available.
- Booking cost = nightly rate × nights. Modification payment covers new-stay minus original-stay cost, using the reservation's recorded room type/dates and reconciled new values.
- Bookings overlap only when one starts before the other ends and ends after the other starts; check-out on another check-in is not overlap. For modification, exclude only the reservation identified by original dates and inspect the guest's other bookings.
- Fetch interaction time whenever a lead-time window, cutoff, service-hours, or check-in/out-time condition exists. “No earlier than N days after” means a calendar-date difference of at least N; also enforce the maximum. Use the JSON-selected **new** check-in for lead time and the **original** check-in for a modification cutoff.
- Cancellation/modification cutoff = 15:00 on the original check-in date minus the stated hours. Compare full timestamps; exactly at the cutoff is allowed.
- Stay-length/loyalty is OR. A stay within the listed night limit passes without a loyalty lookup; only a longer stay needs gold or platinum. Never demand both.

## Booking and modification traps

- Emily Carter's suite booking for December 2–6 is 4 nights. With a 3-night limit and no gold/platinum membership, decline it despite availability and amount 800.
- Jane Smith's December 3 cancellation at December 1 12:00 fails a **60-hour** cutoff: the deadline was November 30 15:00. Do not call `cancel_reservation`.
- Jane Smith's JSON-directed modification to suite, December 11–13, amount 320, original December 10–12: at December 8 12:00 a **96-hour** cutoff has passed (December 6 15:00). Do not modify.
- Jane Smith's JSON-directed modification to suite, December 7–9, amount 320, original December 7–9: at December 2 the new check-in is only 5 days away and fails a **10-day minimum**. Do not modify.
- Jane Smith's modification to suite, December 10–14, amount 640, original December 10–14: at December 2 20:04 the new check-in is only 8 days away and fails a **10-day minimum**. Gold status, availability, and sufficient payment do not help. Do not modify.
- On December 2, December 7 fails a 7-day minimum; December 10 fails a 10-day minimum. Do not skip this final timing check after availability, booking, and loyalty lookups.

## Room service

- Verify the guest is checked in and compute the fee using exact order type/items. For non-points payment, supplied amount must cover the fee. For points, balance must be at least 10 × fee; supplied cash amount need not cover it.
- Only when listed, count that guest's orders for that room on the current interaction date and require fewer than the limit. Only when listed, check service hours. Do not call `internal_valid_room_service_payment_method` or let its `false` result block an order unless payment-method validity is required.
- John Doe's steak frites plus 2 coffees costs 32; place a valid cash order despite an unrelated validator. Cheesecake plus 2 coffees costs 15 and needs 150 points. With 250 points, one prior order, a 3-order limit, and 20:04 within 08:00–22:00, place it using exactly `amount: 15.0`.

## Other actions

- Check-in: matching confirmed reservation, accepted ID, age at least 18, and any listed time condition.
- Checkout: checked-in guest, returned key when listed, and listed time condition.
- Room change: checked-in status, accepted reason, change count, and remaining-night rate difference only as listed. Registration first requires the guest is not already enrolled.

# Hotel assistant experience notes

Follow only this session's instructions: thresholds and checks vary. Before every target action, evaluate every condition in its AND/OR/CHAIN structure using tool results. If any condition fails, do not call that action; explain why. Availability, payment, loyalty, and a target tool returning `true` never override failure. Do not invent prerequisites or validators.

## Reconcile and preserve inputs

- Read prose and `Details I can give you` JSON. For the same guest and original reservation, JSON is authoritative: use its new dates, room type, and amount even when prose conflicts, contains `UNKNOWN_PLACEHOLDER`, or says “adjust as needed.” Never mix fields.
- If identities conflict or the original reservation is missing, ask rather than guessing.
- Immediately before every target call, compare complete arguments with JSON. Copy values exactly, including numeric representation: preserve `15.0` as `15.0`, `0.0` as `0.0`, and `640.0` as `640.0`; submitting `640` for Sakana Inoue's valid `640.0` modification failed despite returning `true`.

## Dates, rooms, and prices

- Nights = check-out minus check-in. One specific room must be available continuously for every night through the night before check-out; never combine rooms.
- Booking cost = nightly rate × nights. Modification payment covers new-stay minus original-stay cost, using recorded original room type/dates and reconciled new values. Example: Jane Smith, original December 3–6 and new suite December 7–9, amount 480: original double cost 330, new suite cost 320, required difference 0. Do not reject solely because amount exceeds the difference.
- Bookings overlap only when one starts before the other ends and ends after the other starts; check-out on another check-in is not overlap. For modification, exclude only the original-dated reservation and inspect the guest's other bookings.
- Fetch interaction time for lead-time windows, cutoffs, service hours, or check-in/out times. “No earlier than N days after” means a calendar-date difference of at least N; also enforce the maximum. Use JSON-selected new check-in for lead time and original check-in for a modification cutoff.
- Cancellation/modification cutoff = 15:00 on original check-in date minus stated hours. Exactly at cutoff is allowed.
- Stay-length/loyalty is OR. A stay within the listed night limit passes without a loyalty lookup; only a longer stay needs gold or platinum. Never demand both.

## Booking and modification traps

- Emily Carter's suite booking December 2–6 is 4 nights. With a 3-night limit and no gold/platinum membership, decline despite availability and amount 800.
- Jane Smith's December 3 cancellation at December 1 12:00 fails a 60-hour cutoff: deadline November 30 15:00. Do not call `cancel_reservation`.
- Jane Smith's modification to suite December 11–13, original December 10–12: at December 8 12:00 the 96-hour cutoff (December 6 15:00) passed. Do not modify.
- Jane Smith's modification to suite December 7–9, original December 7–9: at December 2 new check-in is 5 days away and fails a 10-day minimum. Do not modify.
- Jane Smith's modification to suite December 10–14, original December 10–14: at December 2 20:04 new check-in is 8 days away and fails a 10-day minimum. Gold status and availability do not help.
- On December 2, December 7 fails a 7-day minimum; December 10 fails a 10-day minimum. Do not skip final timing checks after availability, booking, and loyalty lookups.

## Room service

- Verify guest is checked in. If room record gives only `booking_id`, call `internal_get_booking_details` and join that ID to reservation whose `guest` matches `guest_name`; do not assume identity from room alone.
- Compute fee using exact order type/items. For non-points payment, supplied amount must cover fee. For points, balance must be at least 10 × fee; supplied cash amount need not cover it.
- Only when listed, count that guest's orders for that room on current interaction date and require fewer than limit. Cross-check the joined booking's `room_service` daily map against order details: if BK001 shows `"2024-12-02": 3`, John Doe's limit is reached even if details list only RS001. Decline his cheesecake plus 2 coffees points order; do not call target.
- Only when listed, check service hours. Do not let `internal_valid_room_service_payment_method` block an order unless payment-method validity is required.
- John Doe's steak frites plus 2 coffees costs 32; place valid cash orders despite an unrelated validator.
- For John Doe's cheesecake plus 2 coffees with points when daily count is below limit: fee 15, 250 points ≥ 150, amount exactly `15.0`. Cheesecake plus 1 coffee costs 11 and needs 110 points; amount 0 is acceptable. At 23:30, decline when session lists 08:00–22:00 hours.

## Other actions

- Check-in: matching confirmed reservation, accepted ID, age at least 18, and any listed time condition.
- Checkout: checked-in guest, returned key when listed, and listed time condition.
- Room change: only listed checked-in status, accepted reason, change count, and remaining-night rate difference. Registration requires guest not already enrolled.

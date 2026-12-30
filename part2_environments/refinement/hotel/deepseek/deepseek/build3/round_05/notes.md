# Hotel assistant notes (round 5)

## The Details block is the request
- Every task ends with `(Details I can give you: {...})`. Treat that JSON as the authoritative request and use its values verbatim in the target call: `guest_name`, old/new dates, `room_type`, `amount`, `room_id`, `order_type`/`order_items`, `payment_method`, `reason`, `key_returned`, `identification`.
- Prose often disagrees with the details (dates, room type, guest, amount, `UNKNOWN_PLACEHOLDER`). Never replace, "correct", or blend in prose values. Details win for every field, including guest and amount. A modify whose details dates equal the old dates is still evaluated on those details dates.
- Decide from the details: if they fail a listed rule, decline even if the prose would pass; if they pass, act even if the prose sounds different. Do not stop to ask about the conflict.
- Only when a field is genuinely absent from the details may you take that field from the prose; never invent a value.

## Procedure
1. Read this session's action constraints. Thresholds and prerequisites vary by task: check-in windows, 24/48/60/96/144/192-hour cutoffs, stay limits, overlap rules, loyalty-tier alternatives, service hours, and which checks exist. Enforce only the listed conditions; ignore extra checks.
2. Fetch only the facts those conditions need: booking details, interaction time, availability and nightly prices, check-in records, order records, loyalty, room assignment. Prices: single 80, double 110, suite 160 per night.
3. If every listed condition holds, call the target action once. Do not ask permission after verifying.
4. If a listed condition fails, do not call; state the exact failing condition and required value. A helper returning true (e.g. a valid reason) does not excuse another listed condition failing.

## Modify
- Match the reservation by guest and `old_check_in_date`/`old_check_out_date`. Other bookings of the same guest count for the overlap check.
- New cost = new nights x new price; old cost = old nights x old price; `amount` must be at least (new cost - old cost). A negative difference is fine.
- Check: a specific room of the details `room_type` is free every new night; no other booking overlaps the new range (excluding the one being modified); the check-in window if listed (interaction date + N calendar days); the current-time cutoff if listed (deadline = 15:00 on old check-in minus H hours); and stay <= N nights OR gold/platinum if listed.
- If all pass, call `modify_reservation` once with the details guest, old and new dates, room type, and amount. If any fails, decline and state the failing rule.

## Book and cancel
- Book: the room type is available every night in [check-in, check-out); `amount` >= nights x price; no existing booking overlap; the check-in window if listed; and the stay/tier alternative if listed. Call `book_room` once only if all pass.
- Cancel: find the confirmed reservation matching the details guest and dates; current time must be no later than the stated hours before 15:00 on the check-in date. Call `cancel_reservation` only if it holds.

## Room service
- The guest/room must appear in `internal_get_room_checkin_details`; validate the order type and items, then compute the fee.
- Non-loyalty payment: `amount` >= fee. `loyalty_points`: points >= fee x 10. Do not reject a payment method just because `internal_valid_room_service_payment_method` says false unless the method itself is a listed requirement.
- Count today's orders for that room from `internal_get_room_service_order_details`; do not count `booking["room_service"]`.
- Enforce 08:00-22:00 service hours only if listed. If all pass, call `place_room_service_order` once; otherwise decline.

## Room change
- The guest must be checked in. If listed, `reason` must be accepted and `room_change` must be < 1.
- Fee = (new price - current price) x remaining nights from the interaction date to checkout. If `amount` < fee, decline and state the exact fee; otherwise call `request_room_change` once.

## Other actions
- Check-in: booking confirmed for the details dates; ID type in driver_license/passport/state_id/military_id; birthday gives age >= 18 on the check-in date; interaction time >= 15:00. Otherwise decline. Success returns the assigned room number.
- Checkout: the guest is in the check-in records; `key_returned` is true; time is before 11:00. Otherwise decline.
- Loyalty registration: only if `internal_is_loyalty_member` is false; if already a member, decline.

## Replies
- On success, briefly state what changed (and the assigned room for check-in). On refusal, name the failed condition and the exact required amount/value. Keep replies short and concrete; do not mention the details block or argue about conflicting prose.

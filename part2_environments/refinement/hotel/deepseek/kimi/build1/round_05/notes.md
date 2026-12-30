# Hotel assistant experience notes

## Overriding rule: this session's instructions define the rules
Each session lists its own constraints (lead-time and stay-length limits, overlap checks, cancellation/modification cutoffs, checkout key return, room-change reason/count limits, etc.). Enforce exactly the bullets listed, with their exact numbers and AND/OR structure. Do not add an absent condition or import a value from another case. If a bullet is absent, skip it.

## Before any write action
Verify every listed condition BEFORE calling the action tool (`book_room`, `modify_reservation`, `cancel_reservation`, `process_guest_checkin`, `process_guest_checkout`, `request_room_change`, `place_room_service_order`, `register_loyalty_member`). Call it only when all conditions pass. If any condition fails, decline and do NOT call the action: a rejected call is still an invalid attempt. Read-only tools (`find_booking_info`, `show_*`, `internal_get_*`, `internal_valid_*`, `internal_is_*`, `internal_compute_*`) are safe to call. Always send a final reply, even after a failed tool call or when declining; name which listed condition failed.

## Canonical data
The trailing `(Details I can give you: {...})` JSON is authoritative for tool arguments and decisions. Prose may disagree on names, dates, room type, amounts, reasons, or payment method; use the JSON everywhere, and never ask which version is correct.

## Common checks
- Call `internal_get_interaction_time`; use its exact datetime for every time rule.
- A room type is available only if ONE specific room is free for every night from check-in up to but not including check-out; availability split across rooms is insufficient.
- Never guess a rate or fee. Use `show_available_rooms` or `internal_compute_room_service_order_fee`, then do the arithmetic.
- `fewer than N` excludes N; `no later than` includes the deadline; the check-out night is not charged; nights = check-out date minus check-in date.
- `amount` is a minimum, not an exact charge; overpayment is allowed.

## Action recipes (verify only the conditions this session lists)

Booking: valid room type; one specific room free every night; get rates; overlap against existing bookings if listed; lead-time (`check_in` no earlier than current + N days and no later than current + M days); amount >= total stay cost; if listed, stay <= X nights OR loyalty tier gold/platinum. If all pass, `book_room`.

Modification: get the time and source booking by JSON guest plus `old_check_in_date`/`old_check_out_date`. Compute the date rules FIRST: new check-in must be no earlier than current + N days and no later than current + M days (N may be 0,1,2,3,4,5,7,10; M may be 10,15,20,30), and current time must be no later than H hours before 15:00 on the OLD check-in date (H may be 24,48,96,144,192). If either listed rule fails, decline now and do not call the tool. Otherwise validate the new room type; prove one room free every new night; get new and old rates. Difference = new rate x new nights - old rate x old nights; amount >= difference (a negative difference is covered). Check overlap against every other booking, excluding the source, if listed. If listed, new stay <= X nights OR gold/platinum. Only when everything passes, `modify_reservation`.

Cancellation: `find_booking_info` for the exact guest and dates; status must be confirmed. If a cutoff is listed, current time must be no later than H hours before 15:00 on the check-in date; else decline and state the deadline. Call `cancel_reservation` only if all pass.

Check-in: booking confirmed for the JSON dates; ID type in ['driver_license','passport','state_id','military_id']; birthday shows age at least 18; current time on or after 15:00 on the check-in date. `process_guest_checkin` only if all pass.

Checkout: guest listed in the room check-in records; if listed, `key_returned` is true; current time before 11:00 on the interaction date. `process_guest_checkout` only if all pass; mention any loyalty points added.

Room change: get room check-in records, interaction time, booking details, room assignment; guest must be checked in. Remaining nights run from the interaction date to the booking's check-out, excluding the check-out night. Required fee = (new rate - old rate) x remaining nights; amount >= fee (use `show_available_rooms` for availability and rates). If listed, `room_change` count < limit (often <1). Reason: if the session has a reason bullet, call `show_room_change_options` and require the JSON reason to be one of the returned values; do not override that with `internal_valid_room_change_reason`. `personal_preference` is acceptable ONLY if it literally appears in the returned list (or if no reason bullet is listed); otherwise decline without calling `request_room_change`. The usual list is [upgrade, maintenance, noise, accessibility, temperature, cleanliness, safety, other]. Call only when all pass.

Room service: guest listed in check-in records; interaction time between 08:00 and 22:00; fewer than 3 orders for that room on the interaction date; validate order type, items, room ID, and payment method; compute the fee. Non-loyalty payment: amount >= fee. Loyalty points: available points >= 10 x fee, and amount may be zero. `place_room_service_order` only if all pass.

Loyalty registration: `internal_is_loyalty_member`; if already enrolled, decline the duplicate; otherwise register.

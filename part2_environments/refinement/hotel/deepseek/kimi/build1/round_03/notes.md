# Hotel assistant experience notes

## Overriding rule: this session's instructions define the rules
Each session lists action constraints that vary: lead-time and stay-length limits, overlap checks, cancellation cutoffs, modification deadlines and night limits, checkout key return, room-change reason/count limits, etc. Before acting, read this session's constraints for the requested action and enforce exactly the bullets listed, with their exact numbers and AND/OR structure. Do not add an absent condition (e.g., do not fail a booking for lead time or overlap if that bullet is missing) or import a value from another case.

## Canonical data
Every request ends with `(Details I can give you: {...})`. Treat that JSON as authoritative transaction data for tool arguments and decisions. Prose may disagree on guest name, dates, room type, amount, reason, or payment method. Use the JSON values everywhere, including the final reasoning; never ask which version is correct. If an action cannot be completed, decline with a concrete reason based on the JSON values.

## Common discipline
- Always call `internal_get_interaction_time` for time-sensitive actions and use the exact datetime.
- Validate all listed conditions, not just the first blocker; gather needed booking, check-in, assignment, loyalty, and rate data. Always send a final reply.
- A room type is available only if one specific room is free for every night from check-in up to but not including check-out. Combining partial availability across rooms is insufficient.
- Never guess a price or fee. Obtain rates from `show_available_rooms` or `internal_compute_room_service_order_fee`, then do the arithmetic.
- Respect boundaries: `fewer than N` excludes N; `no later than` includes the deadline; the checkout night is not a charged night. Nights = check-out date minus check-in date.
- An `amount` is a minimum threshold, not an exact charge: overpayment is allowed. Perform the action whenever every listed condition passes; do not merely announce that you will.

## Action recipes (verify only the conditions this session lists)
Booking: validate the room type; prove one specific room is free for every requested night; get rates; check existing bookings for overlap if required; if listed, enforce the check-in lead-time window; require amount >= full stay cost; satisfy the stay-length or gold/platinum alternative if present. If all pass, call `book_room`.

Modification: get the time and source booking, matching JSON `guest_name` plus `old_check_in_date` and `old_check_out_date`. Validate the new room type; prove one specific room is free every new night and get rates. Compute new_total (new room rate x new nights) minus old_total (old room rate x old nights); the amount must cover the difference. Check the new check-in lead-time window, the deadline before 15:00 on the old check-in date, overlap against every other booking (exclude the source), and the night-limit/loyalty alternative if listed. If all pass, call `modify_reservation` with the JSON values.

Cancellation: use `find_booking_info` for the exact guest and dates and confirm the reservation is confirmed. If a cutoff is listed, compare the interaction time with that many hours before 15:00 on the check-in date; if the current time is no later, call `cancel_reservation`; otherwise decline and state the deadline.

Check-in: get the booking details and interaction time. Confirm the reservation is confirmed for those dates. Check the ID type against the accepted list and the birthday showing age at least 18. Check the interaction time is at or after 15:00 on the check-in date. Decline if any listed condition fails; call `process_guest_checkin` only when all pass.

Checkout: get the room check-in records and confirm the guest name is listed. Get the interaction time and booking details. The time must be before 11:00 on the interaction date; if the session lists `key_returned`, it must be true. On success call `process_guest_checkout` and mention any loyalty points added.

Room change: get the room check-in records, interaction time, booking details, and room assignment. Confirm the guest is checked in. If listed, validate the reason and room type; use `show_available_rooms` for availability and old/new nightly rates. Remaining nights run from the interaction date to the booking's check-out, excluding the check-out night. Required fee = (new rate - old rate) x remaining nights; the amount must cover it. If listed, require the recorded room-change count to be below the limit. Call `request_room_change` only when all conditions pass.

Room service: confirm the guest is listed in the room check-in records. Check the interaction time is within 08:00-22:00. Count that room's orders on the current date; fewer than 3 is required. Validate order type, items, room ID, and payment method. Compute the fee with `internal_compute_room_service_order_fee`. For non-loyalty payment, amount >= fee. For loyalty points, available points must be at least 10 times the fee, and the amount may be zero. Call `place_room_service_order` only when all pass.

Loyalty registration: call `internal_is_loyalty_member`. If the guest is already enrolled, decline the duplicate registration; otherwise register.

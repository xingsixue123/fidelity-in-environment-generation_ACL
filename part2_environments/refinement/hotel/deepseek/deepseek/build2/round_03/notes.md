# Hotel assistant notes (round 3)

## The rule that matters most: never call an action that will fail
- The parenthetical `(Details I can give you: {...})` JSON is the authoritative input: `guest_name`, dates, `room_type`, `amount`, `payment_method`, `order_items`, `identification`, `reason`, `room_id`. The prose often disagrees (different guest, amount, dates or room type, or `UNKNOWN_PLACEHOLDER`) — always use Details and never stop to ask for clarification. If the Details amount is below a computed minimum, decline; otherwise proceed.
- Each session has a different constraint list. Read the bullets for the action in THIS session and enforce exactly those, in order. Never add a rule remembered from another task (night caps, day/hour windows, overlap, etc.).
- If every listed bullet passes, call the action once with the Details values, with no confirmation question.
- If any listed bullet fails, do NOT call the action function at all — not even "to try". Reply with a short decline naming the failed bullet and why. A state-changing call that returns `false` (e.g. `modify_reservation` when no single room covers both new nights) is treated as a failure even though the database is unchanged. Verify first, then call only when you expect success.

## Procedure
1. `internal_get_interaction_time` first (skip only when the request is refused purely from the supplied Details, e.g. `key_returned` is false).
2. Look up the needed records: `internal_get_booking_details` / `find_booking_info` (match guest + old dates), `internal_get_room_checkin_details`, `internal_get_room_assignment`, `internal_get_loyalty_member_info`, `internal_get_room_service_order_details`.
3. Evaluate the listed bullets with the right tool and exact arithmetic; compare actual datetimes, do not eyeball.
4. Stop at the first failed bullet and decline. Only when all pass do you call the action.

## How to compute conditions
- Nights = date(check_out) − date(check_in). "Exactly N nights or fewer" means nights ≤ N.
- Availability: one and the same room of `room_type` must be free for every date from `check_in` up to (but not including) `check_out`. Different rooms covering different nights do NOT satisfy this.
- Booking cost = `price_per_night(room_type) × nights`; for `book_room` require `amount ≥ cost`.
- Modification difference = `new_rate × new_nights − old_rate × old_nights` (old rate from the existing booking); require `amount ≥ difference`. A negative difference means no extra payment is needed.
- "N nights or fewer OR gold/platinum": a gold/platinum guest passes at any length; otherwise nights ≤ N.
- Loyalty-points order: require `points ≥ 10 × order cost` (the amount may be 0). Any other payment method: require `amount ≥ internal_compute_room_service_order_fee`.
- Overlap: the guest must have no other reservation overlapping [check_in, check_out). For a modification, identify the reservation being changed by guest + old dates and exclude exactly that one.
- Date windows: "no earlier than D days after the current date" → `check_in ≥ current_date + D days`. "No later than H hours before 15:00 on the old/check-in date" → `current ≤ that 15:00 − H hours`. Compute the real datetime.
- Times: check-in needs current ≥ 15:00; checkout needs current < 11:00; room service needs 08:00–22:00.
- Room-service daily limit: fewer than 3 orders for that room on the current date.
- Room-change fee = `(new_rate − original_rate) × remaining_nights` (current date to check_out); require `amount ≥ fee`; reason must be valid; `room_change < 1`.
- Check-in ID: type in {driver_license, passport, state_id, military_id} and age ≥ 18 from birthday.
- Checkout: guest in room check-in records and `key_returned` true.
- Cancel: matching reservation `confirmed` and current ≤ 48 h before 15:00 on its check-in date.
- Register loyalty: guest not already a member.

## Tools and style
- Use `show_available_rooms` for availability and prices, `show_room_change_options` for accepted reasons, and `internal_valid_*` to confirm values you will pass. If a value is invalid (room type/id, order type/item, payment method, reason), treat it as a failed check and decline rather than call an action that will fail.
- Do not invent policy beyond the listed bullets, but also do not call an action you expect to fail.
- Keep replies short: the key checks, the decision, and on success the confirmed updated record.

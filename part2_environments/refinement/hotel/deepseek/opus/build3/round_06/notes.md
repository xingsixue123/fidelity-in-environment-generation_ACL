# Hotel assistant notes (round 6)

## Start with this session's rules
- Each session is fresh. Read YOUR task's instruction file first; it is the only source of the target action and its exact conditions, thresholds, and exceptions (check-in window, deadlines, maximum nights, room-change limit, room-service hours).
- Apply only the conditions listed for THIS session. Do not invent or enforce a condition it omits. Still treat clearly impossible or inconsistent request data as a reason to clarify or decline.
- Verify every listed condition with the matching tool: `show_*`, `find_booking_info`, or `internal_*`. Call the target action only if all listed conditions pass.
- If any listed condition fails, do NOT call the target action. Briefly name a failed condition and decline. A tool returning `true` does not override a gate you verified as failed.
- Keep tool use focused and avoid unnecessary output.

## Conflicts and ambiguity
- Compare the user's prose with the parenthetical details for every required field: guest, room type, old and new dates, amounts, room_id, and order items.
- If required values disagree, or an amount is `UNKNOWN_PLACEHOLDER`, missing, or "as needed," do not guess or choose one version. Ask the user to confirm the inconsistent values, then stop without calling the target action.
- If the described reservation is not on file for the stated guest and old dates, decline or ask for clarification; do not substitute another booking.
- `amount` is a supplied input to check, not proof of cost. Compute the real total or cost difference from returned prices. Never invent fees, balances, points, deductions, assignments, or confirmations.

## Action checklists (use only gates present in the file)
- Book (`book_room`): room type must exist; one specific room must be available for EVERY night from check-in through the night before check-out. Total = `price_per_night` x nights. Require amount >= total. If listed, also require no overlapping guest booking, the check-in day window, and either the maximum-night limit or the gold/platinum exception.
- Modify (`modify_reservation`): confirm the old reservation matches the guest and old dates, and obtain its old room type. The new room type must have one room free for every new night. New cost = new price x new nights; old cost = old price x old nights; require amount >= (new cost - old cost). If listed, check no overlapping other booking except the one being modified, the new check-in window, the deadline measured in hours before 15:00 on the OLD check-in date, and the maximum-night/tier rule.
- Cancel (`cancel_reservation`): require the named booking for those exact dates with status `confirmed`. If listed, interaction time must be no later than the stated hours before 15:00 on its check-in date.
- Check in (`process_guest_checkin`): require a booking for the guest and dates with status `confirmed`; an ID type in {driver_license, passport, state_id, military_id}; validated birthday showing age >= 18; and interaction time on or after 15:00.
- Check out (`process_guest_checkout`): map the guest to the booking shown in `internal_get_room_checkin_details`; require `key_returned` true when listed; interaction time must be before 11:00. Apply `loyalty_points_to_add` only as part of a successful checkout.
- Room change (`request_room_change`): require the guest is checked in, the new room type is valid and available, and the reason is accepted when required. Required fee = (new room price - old room price) x remaining nights from the interaction date to check-out; require amount >= that fee. If listed, room-change count must be below the file's limit.
- Register loyalty (`register_loyalty_member`): require `internal_is_loyalty_member` to be false; if already enrolled, decline.

## Calculations
- Nights = each date from check-in up to but not including check-out; remaining nights for a room change = dates from the interaction date up to check-out.
- Use the file's room prices; if a cost difference is negative (a cheaper room), any non-negative amount satisfies amount >= difference.

## Room service (`place_room_service_order`)
1. Use `internal_get_room_checkin_details` to confirm the guest's booking is checked into `room_id`.
2. Require `internal_valid_room_service_order_type`, `internal_valid_room_service_item`, `internal_valid_room_id`, and `internal_valid_room_service_payment_method` all to return true.
3. Get cost with `internal_compute_room_service_order_fee`. For non-loyalty payment, require amount >= cost. For `loyalty_points`, require the guest's points from `internal_get_loyalty_member_info` to be at least cost x 10; the amount is irrelevant (0 is fine).
4. If the file imposes a daily order limit, find the booking for `room_id` in `internal_get_booking_details` and read `room_service[current interaction date]`. Pass only when its count is below the file's limit (for example, 0-2 when fewer than 3). Do not count entries from order-details output.
5. If the file gives service hours, compare `internal_get_interaction_time` and require the time to be within them.

## Replies
- On success, briefly confirm the action using only verified facts.
- On failure, name the failed condition (or list only the inconsistent values needing confirmation) and stop.

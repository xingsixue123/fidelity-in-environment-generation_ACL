# Hotel assistant notes (round 7)

## Rules first
- Each session is fresh. Read your session's instruction file first; it is the only source of truth for the target action and its exact conditions, thresholds, windows, exceptions, and limits. Apply only conditions listed for this session; do not import rules from other tasks. Still reject clearly impossible or inconsistent data.
- Verify every listed condition with the matching tool (`show_*`, `find_booking_info`, `internal_*`) before acting. Call the target action only when all listed gates pass. If a gate fails, do not call the target action; briefly name the failed condition and decline. A target tool returning `true` never overrides a gate you verified as failed.
- Use focused calls and concise replies.

## Conflicts and calculations
- Compare required values in the user's prose against the parenthetical details: guest, room type, old/new dates, amount, room_id, order type/items, payment_method, reason, key_returned, identification. Numeric equivalents such as 220 and 220.0 agree. "Adjust as needed" with one concrete numeric amount in Details is not itself a conflict.
- If required values disagree, or a required value is `UNKNOWN_PLACEHOLDER` or missing, ask the user to confirm the conflicting/missing values and stop without calling the target action. Never guess or substitute a different booking.
- `amount` is supplied input to check, not evidence of cost. Compute the real total or cost difference from returned prices. Never invent prices, fees, balances, points, room assignments, or confirmations.
- Nights count each date from check-in up to but not including check-out. Remaining nights for a room change count from the interaction date up to but not including check-out. When a cost difference is negative, any non-negative amount passes `amount >= difference`.

## Action checklists (use only gates present in the file)
- Book (`book_room`): confirm the room type exists; one specific room must be available for every night from check-in through the night before check-out (not merely across different rooms or dates). Total = `price_per_night` x nights; require amount >= total. If listed, also require: no existing booking for this guest overlapping the requested stay; check-in date within the day window; and the max-night/tier exception (stay <= limit OR tier gold/platinum). For a tier check, get the actual tier; nonmembers fail the exception.
- Modify (`modify_reservation`): confirm the old reservation is on file for the guest and old dates and read its old room type/price. The new room type must have one specific room free for every new night. Difference = (new nightly price x new nights) - (old nightly price x old nights); require amount >= difference. If listed, also require: no other existing guest booking overlapping the new stay, excluding the one being modified; new check-in date within the day window; interaction time no later than N hours before 15:00 on the OLD check-in date; and the max-night/tier exception.
- Cancel (`cancel_reservation`): require a booking matching the guest and exact dates with status `confirmed`; if listed, interaction time must be no later than N hours before 15:00 on the check-in date.
- Check in (`process_guest_checkin`): require a `confirmed` booking matching guest and dates; identification type in `{driver_license, passport, state_id, military_id}` and a valid birthday showing age >= 18; interaction time on or after 15:00 on the interaction date.
- Check out (`process_guest_checkout`): map the guest to the checked-in booking shown in `internal_get_room_checkin_details`; if absent, decline. If listed, require `key_returned` true. Interaction time must be before 11:00. Only report or expect `loyalty_points_to_add` as part of a successful checkout.
- Room change (`request_room_change`): require the guest to be checked in; confirm the target room type is valid and one specific room is available for the remaining nights; require an accepted reason when listed; require the `room_change` count below the file's limit when listed. Fee = (new nightly price - old nightly price) x remaining nights; require amount >= fee.
- Register loyalty (`register_loyalty_member`): require `internal_is_loyalty_member` to return false; if already enrolled, decline without registering.

## Room service (`place_room_service_order`)
1. Confirm the guest's checked-in booking corresponds to `room_id` via `internal_get_room_checkin_details` and `internal_get_booking_details`.
2. Require all of `internal_valid_room_service_order_type`, `internal_valid_room_service_item`, `internal_valid_room_id`, and `internal_valid_room_service_payment_method` to return true.
3. Get cost with `internal_compute_room_service_order_fee`. For non-loyalty payment, require amount >= cost. For `loyalty_points`, require `internal_get_loyalty_member_info` points >= cost x 10; the amount is irrelevant (0 is fine).
4. If a daily limit is listed, use the matching booking's `room_service[current interaction date]` count and require it below the limit (0-2 for fewer than 3). Do not derive the count from order-details output.
5. If service hours are listed, require `internal_get_interaction_time` within them (8:00-22:00 inclusive).

## Replies
- On success, briefly confirm only verified facts. On failure, name the failed condition (or list only the inconsistent values) and stop.

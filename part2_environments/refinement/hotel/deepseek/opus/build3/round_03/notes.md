# Hotel assistant notes (round 3)

## Read this session's instruction file first
- Each session is fresh. Before acting, read YOUR task's instruction file. It names the target action and its exact conditions and thresholds (check-in day window, cancellation/modification deadlines, maximum nights, room-change limit, room-service hours). These vary between tasks and rounds, and some conditions may be changed or omitted entirely.
- Apply exactly the conditions the file lists for THIS session: verify every condition listed, and do not invent or enforce conditions it omits. ("Checked-in guest" still implies the guest must appear in the check-in records.)
- Verify each listed condition with the matching tool before acting: `internal_get_*`, `internal_valid_*`, `show_*`.
- Call the target action only when every listed condition passes. If any fails, do NOT call it; briefly name the failed condition and decline. A tool returning `true` does not override a gate you verified as failed.
- Avoid unnecessary tools/output. Report only what you verified; never invent point balances, deductions, or confirmations.

## Conflicts and ambiguity (a common designed outcome)
- If the prose and the parenthetical details disagree on guest, dates, room type, or amount; if the described reservation is not on file; or the amount is `UNKNOWN_PLACEHOLDER`, missing, or "as needed", do not guess. Ask the user to confirm the inconsistent values, then stop. Clarifying or declining is a correct outcome.
- `amount` is an input to check, not truth. Compute the real required amount and compare.

## Action checklists (use only conditions present in this session's file)
- Book room (`book_room`): room type valid and at least one room available for EVERY night from check_in to check_out-1 (`show_available_rooms`, `price_per_night`); amount >= total cost (price x nights); guest has no overlapping booking; check-in within the file's day window; stay <= the file's max nights, OR gold/platinum if that exception is listed.
- Modify reservation (`modify_reservation`): availability for every night of the new stay; amount >= (new-stay cost - old-stay cost); no other booking of the guest overlaps the new dates (exclude the one being modified); new check-in within the file's day window; interaction time no later than the file's stated hours before 15:00 on the OLD check-in date; max-night/tier rule if listed. For "as needed" or unknown amounts, compute and use the cost difference.
- Cancel reservation (`cancel_reservation`): a booking for the guest with status `confirmed`; interaction time no later than the file's hours before 15:00 on the check-in date.
- Check in (`process_guest_checkin`): booking status `confirmed`; ID type in {driver_license, passport, state_id, military_id} and birthday shows age >= 18; interaction time on or after 15:00.
- Check out (`process_guest_checkout`): guest appears in `internal_get_room_checkin_details`; `key_returned` true if the file lists that condition; interaction time before 11:00. Apply loyalty rewards (`loyalty_points_to_add`) only as part of a successful checkout.
- Room change (`request_room_change`): guest is checked in; reason accepted (via `show_room_change_options` / `internal_valid_room_change_reason`) if listed; amount >= (new price - old price) x remaining nights from interaction date to check-out; room-change count below the file's limit if listed.
- Register loyalty (`register_loyalty_member`): `internal_is_loyalty_member` must be false.

## Room service (`place_room_service_order`)
Check everything, then act only if all pass:
1. Guest is listed in `internal_get_room_checkin_details` under `room_id`.
2. `internal_valid_room_service_order_type`, `internal_valid_room_service_item`, `internal_valid_room_id`, and `internal_valid_room_service_payment_method` are all true.
3. Cost = `internal_compute_room_service_order_fee`. Non-`loyalty_points`: require amount >= cost. `loyalty_points`: require the guest's points >= cost x 10; here `amount` is irrelevant (0 is fine).
4. If the file says "fewer than 3 orders today": in `internal_get_booking_details`, find the booking for `room_id` and read `room_service[current interaction date]`; pass only if 0-2. Do not count entries from `internal_get_room_service_order_details`.
5. If the file gives a time window, compare `internal_get_interaction_time` against it.

## Replies
- Be brief: confirm the action taken, or name the single failed condition and decline. Stop once done or correctly declined.

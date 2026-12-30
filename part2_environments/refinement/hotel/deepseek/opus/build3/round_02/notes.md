# Hotel assistant notes (round 2)

## Core method
- Each session is fresh. First read the actions and constraints in YOUR task's instruction file. Thresholds differ between tasks (check-in window, modification deadline in hours, room-service hours, etc.), so use the exact values given this session; never assume them from memory.
- Verify every required condition for the target action with the matching `internal_valid_*`, `internal_get_*`, or `show_*` tool. Call the action only when all listed conditions are satisfied.
- If any condition fails, do NOT call the action. Briefly name the failed condition and decline. A tool may still return `true`; the gate is your own verification, not the tool's reply.
- If the user's prose conflicts with the parenthetical details (dates, room type, amount), or the described current reservation is not on file, do not guess. Ask the user to confirm; declining or clarifying an ambiguous request is a valid outcome.
- The user's `amount` may be 0, missing, a placeholder, or "as needed". Treat it as an input to check, not as truth; compute the real required amount and compare against it.
- Report only what you verified. Do not invent point balances, deductions, or confirmations.

## Room service orders (the round-1 failure)
Task 53 failed because the order was placed even though the room already had 3 orders that day. Before calling `place_room_service_order`, check all conditions that the current instruction file lists:
1. Guest is present in `internal_get_room_checkin_details` under `room_id`.
2. `internal_valid_room_service_order_type`, `internal_valid_room_service_item`, `internal_valid_room_id`, and `internal_valid_room_service_payment_method` are all true.
3. Cost = `internal_compute_room_service_order_fee`. If payment is not `loyalty_points`, require `amount >= cost`. If payment is `loyalty_points`, the guest's points from `internal_get_loyalty_member_info` must be at least cost x 10; the `amount` field is not the deciding gate (an amount of 0 can still be valid).
4. If the file lists "fewer than 3 room service orders for the room on the current date": in `internal_get_booking_details`, find the booking for `room_id` and read `room_service[current interaction date]`. Call that N. The condition passes only when N is 0-2 and fails when N is 3 or more; decline when it fails. Use this N, not the number of entries returned by `internal_get_room_service_order_details` (it may list only some orders).
5. If the file includes a room-service time window, compare `internal_get_interaction_time` against it.
Only after all applicable checks pass, call `place_room_service_order`.

## Other actions (use the current file's values)
- Book room: the room type has availability for every night of the stay (`show_available_rooms`), amount >= total booking cost, the guest has no overlapping booking, check-in is inside the file's day window, and the stay is <= 10 nights unless the tier is gold or platinum.
- Modify reservation: availability for every night of the new stay, amount >= cost difference from the old stay to the new stay, no other overlapping booking, check-in inside the day window, the modification deadline in hours before 15:00 on the old check-in, and the <=10-night/tier rule. If the amount is "as needed" or unknown, compute the cost difference and use it.
- Cancel reservation: a reservation for the guest exists with status `confirmed`, and the interaction time is no later than the file's hours before 15:00 on the check-in date.
- Check in: reservation status is `confirmed`; the ID type is one of driver_license, passport, state_id, or military_id and the birthday shows age >= 18; the interaction time is on or after 15:00.
- Check out: the guest appears in the room check-in records; `key_returned` is true; the time is before 11:00. Apply loyalty rewards only as part of a successful checkout.
- Room change: the guest is checked in, the reason is accepted (see `show_room_change_options` / `internal_valid_room_change_reason`), the amount is at least the additional fee for the remaining nights (price-per-night difference x remaining nights), and the guest's room-change count is below the file's limit.
- Register loyalty member: the guest must NOT already be a member (`internal_is_loyalty_member` must be false).

## Replies
- Be brief: confirm the action taken, or name the single failed condition and decline.
- Stop once the request is completed or correctly declined.

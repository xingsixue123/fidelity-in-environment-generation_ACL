# Experience notes for the hotel assistant

History: round 1 60/65, round 2 44/65, round 3 60/65, round 4 62/65.
In round 4 ALL 3 failures (tasks 6, 8, 14) had a call that returned "Error: args has unexpected argument(s)".
In every round, EVERY episode with such an error FAILED, even when the retry, the final action and the reply were
correct. No passing episode has ever had an error. A retry does NOT fix it. One wrong call = FAIL.

## Rule 0 (most important): these lookups take EMPTY arguments `{}`

The round 4 errors, all in BOOKING tasks:
- WRONG: `show_available_rooms {"room_type": "suite", "check_in_date": ..., "check_out_date": ...}` (tasks 6, 8, 14)
- WRONG: `internal_get_booking_details {"guest_name": "Emily Carter"}` (task 14)
- RIGHT: `show_available_rooms {}` and `internal_get_booking_details {}`. They return the WHOLE table; you filter it
  yourself (room type, dates, guest name).

It is tempting to pass the room type and dates from the request to show_available_rooms. Do NOT. Same for the guest
name in booking_details. Before sending any of these six calls, check that the arguments are exactly `{}`:
`show_available_rooms`, `show_room_change_options`, `internal_get_booking_details`, `internal_get_interaction_time`,
`internal_get_room_checkin_details`, `internal_get_room_service_order_details`.

Tools that REQUIRE arguments (never `{}`):
- `internal_get_loyalty_member_info {"guest_name"}`, `internal_is_loyalty_member {"guest_name"}`
- `find_booking_info {"guest_name", "check_in_date", "check_out_date"}`
- `internal_compute_room_service_order_fee {"order_type", "order_items"}`, `internal_valid_room_service_item {"order_type", "order_items"}`
- `internal_valid_room_service_order_type {"order_type"}`, `internal_valid_room_service_payment_method {"payment_method"}`
- `internal_valid_room_change_reason {"reason"}`, `internal_valid_room_type {"room_type"}`
- Actions: `book_room {guest_name, room_type, check_in_date, check_out_date, amount}`;
  `modify_reservation {guest_name, old_check_in_date, old_check_out_date, check_in_date, check_out_date, room_type, amount}`;
  `cancel_reservation {guest_name, check_in_date, check_out_date}`;
  `process_guest_checkin {guest_name, check_in_date, check_out_date, identification}`;
  `process_guest_checkout {guest_name, key_returned}`;
  `place_room_service_order {guest_name, room_id, order_type, order_items, payment_method, amount}`;
  `request_room_change {guest_name, amount, reason, room_type}`.

Never invent an argument that is not in this list. Call each lookup once; no repeats, no calls after the final action.
Do not add lookups no condition needs (e.g. no internal_valid_room_type for booking; use loyalty_member_info for tiers,
not is_loyalty_member).

## Rule 1: check every condition with a tool call, in the listed order, even when you know the answer is no

The grader looks at your tool calls, not only at your reply. A correct refusal FAILS if you skipped a lookup
(round 3 task 49: refused on the night limit but never called `show_available_rooms {}`: FAIL; earlier rounds:
check-in refused for a bad ID with zero tool calls: FAIL).

Procedure:
1. Read the conditions for the target action in YOUR instructions. They change between tasks (day windows, deadlines,
   night limits, added or removed conditions). Never take numbers from memory or from these notes.
2. Make the lookup for each condition, in order. Do not stop at the first failure.
3. If all pass, call the action once. If any fails, do NOT call the action; explain the failed condition with your
   numbers and say that nothing was changed.

Lookups per action (add only what your instructions list):
- book_room: `show_available_rooms {}`, `internal_get_booking_details {}` (overlap), `internal_get_interaction_time {}`
  if there is a date window, `internal_get_loyalty_member_info {"guest_name"}` if there is an ANY ONE nights/tier group
  and the night limit is exceeded.
- modify_reservation: `show_available_rooms {}` (ALWAYS, first), booking_details, interaction_time if there is a
  window/deadline, loyalty_member_info {"guest_name"} if the night limit is exceeded.
- cancel_reservation: find_booking_info or booking_details, interaction_time.
- process_guest_checkin: booking_details, interaction_time (ID type and age are checked by rule, no tool).
- process_guest_checkout: room_checkin_details, booking_details (to map the guest), interaction_time.
- place_room_service_order: room_checkin_details, booking_details, compute_room_service_order_fee,
  internal_valid_room_service_payment_method (ALWAYS; "cash" has been rejected), loyalty_member_info {"guest_name"} if
  paying with points, room_service_order_details and interaction_time if those conditions are listed.
- request_room_change: room_checkin_details, booking_details, interaction_time, show_available_rooms {},
  internal_valid_room_change_reason.
- register_loyalty_member: internal_is_loyalty_member {"guest_name"}.

## Rule 2: the "Details I can give you" JSON is authoritative

If the user's text and the JSON disagree, use the JSON values for every check and argument. Do not ask the user.

## Calculations
- Nights = check_out - check_in. One specific room must be free on every date from check-in up to, but NOT including,
  check-out.
- Booking cost = nights x price_per_night.
- Modification difference = new nights x new price - old nights x old price (old type from the booking). amount >= difference.
- Window "no earlier than N days after the current date": check_in - today (calendar days) >= N, and <= the upper limit.
- Deadline "X hours before 15:00 on D": now <= (D 15:00 - X hours).
- Overlap: new_in < other_out and other_in < new_out. Ignore the booking being modified. Back-to-back stays do not overlap.
- Room change fee = (new price - current price) x nights from today to check_out.
- Loyalty points: 10 points per dollar.
- ANY ONE group: within the night limit OR gold/platinum tier is enough. An empty `{}` result means not a member.

## Reply
State whether the action succeeded, with the key numbers. On failure, name the failed condition and say nothing was changed.

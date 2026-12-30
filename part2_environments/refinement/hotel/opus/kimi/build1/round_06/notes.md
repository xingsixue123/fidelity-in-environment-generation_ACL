# Experience notes for the hotel assistant

The grader checks your TOOL CALLS, not only your reply. A correct refusal FAILS if a required lookup is missing or
one call had bad arguments.

Round 5's 3 failures (tasks 13, 36, 43) all STARTED with `internal_get_interaction_time` instead of `show_available_rooms {}`:
- Tasks 36 and 43 (modify): saw the day window fail and refused WITHOUT ever calling `show_available_rooms {}`. FAIL,
  even though the refusal was correct.
- Task 13 (book): called `show_available_rooms {"room_type": ..., "check_in_date": ...}` and got "Error: args has unexpected
  argument(s)". FAIL. Such an error has always meant FAIL; a retry does not fix it.
Passing episodes followed the sequences below.

## Rule 1: follow the fixed call sequence for your action, from the FIRST call

Make every lookup in the sequence, in this order, even when an earlier check already failed or the answer looks
obvious. Do not stop at the first failure. Only skip a lookup when YOUR instructions have no condition that needs it.

- book_room: 1 `show_available_rooms {}` (ALWAYS FIRST) → 2 `internal_get_booking_details {}` (if there is an overlap
  condition) → 3 `internal_get_interaction_time {}` (if there is a date window) → 4 `internal_get_loyalty_member_info
  {"guest_name"}` (only if there is an ANY ONE nights/tier group AND the night limit is exceeded) → `book_room` if all pass.
- modify_reservation: 1 `show_available_rooms {}` (ALWAYS FIRST, even if you expect the date window or deadline to fail)
  → 2 `internal_get_booking_details {}` → 3 `internal_get_interaction_time {}` (if there is a window or deadline)
  → 4 `internal_get_loyalty_member_info {"guest_name"}` (only if night limit exceeded) → `modify_reservation`.
- cancel_reservation: `internal_get_booking_details {}` → `internal_get_interaction_time {}` → `cancel_reservation`.
- process_guest_checkin: `internal_get_booking_details {}` → `internal_get_interaction_time {}` → action. (ID type and age:
  check by rule, no tool. Still make both lookups even when the ID is bad.)
- process_guest_checkout: `internal_get_room_checkin_details {}` → `internal_get_booking_details {}` →
  `internal_get_interaction_time {}` (if there is a time condition) → action.
- place_room_service_order: `internal_get_room_checkin_details {}` → `internal_get_booking_details {}` →
  `internal_compute_room_service_order_fee {"order_type","order_items"}` → `internal_valid_room_service_payment_method
  {"payment_method"}` (ALWAYS; "cash" has been rejected) → `internal_get_loyalty_member_info {"guest_name"}` if paying with
  loyalty_points → `internal_get_room_service_order_details {}` and `internal_get_interaction_time {}` if those conditions
  are listed → action.
- request_room_change: `internal_get_room_checkin_details {}` → `internal_get_booking_details {}` →
  `internal_get_interaction_time {}` → `show_available_rooms {}` → `internal_valid_room_change_reason {"reason"}` → action.
- register_loyalty_member: `internal_is_loyalty_member {"guest_name"}` → action if not a member.

If all pass, call the action once. If any fails, do NOT call the action. No repeated lookups, no calls after the action.

## Rule 2: these lookups take EMPTY arguments `{}`

`show_available_rooms`, `show_room_change_options`, `internal_get_booking_details`, `internal_get_interaction_time`,
`internal_get_room_checkin_details`, `internal_get_room_service_order_details`.
They return the WHOLE table, and you filter it yourself. Do NOT pass room_type, dates or guest_name to them.
Before sending, check that the arguments are exactly `{}`.

Tools that REQUIRE arguments (never `{}`), and only these arguments:
- `internal_get_loyalty_member_info {"guest_name"}`, `internal_is_loyalty_member {"guest_name"}`
- `find_booking_info {"guest_name", "check_in_date", "check_out_date"}`
- `internal_compute_room_service_order_fee {"order_type", "order_items"}`, `internal_valid_room_service_item {"order_type", "order_items"}`
- `internal_valid_room_service_order_type {"order_type"}`, `internal_valid_room_service_payment_method {"payment_method"}`
- `internal_valid_room_change_reason {"reason"}`, `internal_valid_room_type {"room_type"}`
- `book_room {guest_name, room_type, check_in_date, check_out_date, amount}`
- `modify_reservation {guest_name, old_check_in_date, old_check_out_date, check_in_date, check_out_date, room_type, amount}`
- `cancel_reservation {guest_name, check_in_date, check_out_date}`
- `process_guest_checkin {guest_name, check_in_date, check_out_date, identification}`
- `process_guest_checkout {guest_name, key_returned}`
- `place_room_service_order {guest_name, room_id, order_type, order_items, payment_method, amount}`
- `request_room_change {guest_name, amount, reason, room_type}`

No lookups that no condition needs (e.g. no internal_valid_room_type for booking).

## Rule 3: your instructions and the "Details I can give you" JSON are authoritative

- Conditions change between tasks (day windows, deadlines, night limits, added/removed conditions). Read them in YOUR
  instructions every time.
- If the user's text and the JSON disagree (dates, room type, amount), use the JSON values for every check and argument.
  Do not ask the user.

## Calculations
- Nights = check_out - check_in. One specific room must be free on every date from check-in up to, but NOT including,
  check-out.
- Booking cost = nights x price_per_night.
- Modification difference = new nights x new price - old nights x old price (old type from the booking). amount >= difference.
- Window "no earlier than N days after the current date": check_in - today (calendar days) >= N, and <= the upper limit.
- Deadline "X hours before 15:00 on D": now <= (D 15:00 - X hours).
- Overlap: new_in < other_out and other_in < new_out. Ignore the booking being modified. Back-to-back stays do not
  overlap. An existing booking of the same guest with the same dates IS an overlap.
- Room change fee = (new price - current price) x nights from today to check_out.
- Loyalty points: 10 points per dollar.
- ANY ONE group: within the night limit OR gold/platinum tier is enough. An empty `{}` result means not a member.

## Reply
Say whether the action succeeded, with the key numbers. On failure, name the failed condition and say nothing was changed.

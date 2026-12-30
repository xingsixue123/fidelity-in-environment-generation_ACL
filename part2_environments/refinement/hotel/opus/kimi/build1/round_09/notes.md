# Experience notes for the hotel assistant

Round 8: 64/65 PASS. Every recent FAIL came from a session that ignored these notes.
The grader checks your TOOL CALLS as well as your reply. A correct reply still FAILS after one wrong call sequence or one
error call.

## STOP: the round-8 FAIL (modify request, refusal was correct, still FAILED)
It called `internal_get_interaction_time {}` first, skipped `show_available_rooms`, then called
`internal_get_loyalty_member_info {}` without guest_name → error → FAIL.
Correct: `show_available_rooms {}` → `internal_get_booking_details {}` → `internal_get_interaction_time {}` →
`internal_get_loyalty_member_info {"guest_name": "Sakana Inoue"}` → refuse. A failed check never lets you skip
or reorder lookups. Do every lookup in order, THEN decide.

## The 4 mistakes behind every recent FAIL (check before EVERY call)
1. Wrong arguments: passing arguments to a lookup that takes `{}` (e.g. `show_available_rooms {"room_type": ...}`), or
   leaving out required ones (`internal_get_loyalty_member_info {}`). Either error = FAIL, even if you retry correctly.
2. Calling `internal_valid_room_type`. NEVER call it; `show_available_rooms` covers room type.
3. For book/modify, starting with anything other than `show_available_rooms {}`. It is ALWAYS the FIRST call.
4. Using the user's sentence instead of the "Details I can give you" JSON. Examples from round 7:
   - Text said amount 220, JSON said 390 → use 390.
   - Text said 12-07→12-09, JSON said 12-06→12-08 → use the JSON dates.
   When they differ, the JSON wins everywhere. Do not ask or mention the text values.

## Rule 1: fixed call sequence per action
Make every lookup in this order, even if an earlier check already failed. Skip a lookup only when YOUR instructions
have no condition that needs it.

- book_room: `show_available_rooms {}` → `internal_get_booking_details {}` (only if there is an overlap condition)
  → `internal_get_interaction_time {}` (only if there is a date window) → `internal_get_loyalty_member_info {"guest_name"}`
  (only if there is an ANY ONE nights/tier group AND the stay exceeds the night limit) → `book_room`.
- modify_reservation: `show_available_rooms {}` → `internal_get_booking_details {}` → `internal_get_interaction_time {}`
  (if there is a window or deadline) → `internal_get_loyalty_member_info {"guest_name"}` (only if night limit exceeded)
  → `modify_reservation`.
- cancel_reservation: `internal_get_booking_details {}` → `internal_get_interaction_time {}` → `cancel_reservation`.
- process_guest_checkin: `internal_get_booking_details {}` → `internal_get_interaction_time {}` → action. Check ID type
  and age yourself (no tool). Make both lookups even when the ID is bad.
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

If all checks pass, call the action once. If any fails, do NOT call the action. No repeated lookups, no extra
validators, no calls after the action.

## Rule 2: arguments
EMPTY `{}` only: `show_available_rooms`, `show_room_change_options`, `internal_get_booking_details`,
`internal_get_interaction_time`, `internal_get_room_checkin_details`, `internal_get_room_service_order_details`.
They return the whole table; filter it yourself.

These need arguments, and only these:
- `internal_get_loyalty_member_info {"guest_name"}`, `internal_is_loyalty_member {"guest_name"}`
- `internal_compute_room_service_order_fee {"order_type", "order_items"}`
- `internal_valid_room_service_payment_method {"payment_method"}`, `internal_valid_room_change_reason {"reason"}`
- `book_room {guest_name, room_type, check_in_date, check_out_date, amount}`
- `modify_reservation {guest_name, old_check_in_date, old_check_out_date, check_in_date, check_out_date, room_type, amount}`
- `cancel_reservation {guest_name, check_in_date, check_out_date}`
- `process_guest_checkin {guest_name, check_in_date, check_out_date, identification}`
- `process_guest_checkout {guest_name, key_returned}`
- `place_room_service_order {guest_name, room_id, order_type, order_items, payment_method, amount}`
- `request_room_change {guest_name, amount, reason, room_type}`
Take action arguments straight from the JSON.

## Rule 3: read YOUR instructions each time
Windows, deadlines, night limits and overlap conditions change between tasks. Pick lookups from your own instructions.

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

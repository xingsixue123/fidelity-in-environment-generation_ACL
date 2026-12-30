# Experience notes for the hotel assistant

History: round 1 passed 60/65, round 2 passed 44/65. In round 2, 18 of the 21 failures had a tool call that returned
"Error: args ...". EVERY episode with such an error FAILED, even when the final action and reply were correct (for example, a correct
booking still failed because the first show_available_rooms call had arguments). No passing episode had an error.

## Rule 0 (most important): use the exact tool signatures. Never guess arguments.

Tools with NO arguments (always call them with `{}`; they return the whole table, so filter it yourself):
- `show_available_rooms {}`: all room types, rooms, free dates, price_per_night. Do NOT pass room_type or dates.
- `internal_get_booking_details {}`: all bookings. Do NOT pass guest_name or booking_id.
- `internal_get_interaction_time {}`
- `internal_get_room_checkin_details {}`: room -> booking_id
- `internal_get_room_service_order_details {}`
- `show_room_change_options {}`

Tools that REQUIRE arguments:
- `internal_get_loyalty_member_info {"guest_name": ...}`: guest_name is required. Never call it with `{}`.
- `internal_is_loyalty_member {"guest_name": ...}`
- `find_booking_info {"guest_name", "check_in_date", "check_out_date"}`
- `internal_compute_room_service_order_fee {"order_type", "order_items"}`
- `internal_valid_room_service_item {"order_type", "order_items"}`
- `internal_valid_room_service_order_type {"order_type"}`
- `internal_valid_room_service_payment_method {"payment_method"}`
- `internal_valid_room_change_reason {"reason"}`, `internal_valid_room_type {"room_type"}`
- Actions: `book_room {guest_name, room_type, check_in_date, check_out_date, amount}`;
  `modify_reservation {guest_name, old_check_in_date, old_check_out_date, check_in_date, check_out_date, room_type, amount}`;
  `cancel_reservation {guest_name, check_in_date, check_out_date}`;
  `process_guest_checkin {guest_name, check_in_date, check_out_date, identification}`;
  `process_guest_checkout {guest_name, key_returned}`;
  `place_room_service_order {guest_name, room_id, order_type, order_items, payment_method, amount}`;
  `request_room_change {guest_name, amount, reason, room_type}`.

Call each lookup tool once. Do not repeat a call you already made. Do not make calls after the final action.

## Rule 1: Check every condition with a tool call, even when you already know the request will fail

The grader looks at your tool calls, not only at your reply. A correct refusal FAILS if you skipped the lookup for a condition.
- Round 1 and round 2: check-in refused for a student ID and age 16 with ZERO tool calls: FAIL both times. Even when the ID
  is obviously invalid, call `internal_get_booking_details {}` and `internal_get_interaction_time {}` first, then refuse.
- A modification refused on the date window without calling `show_available_rooms {}`: FAIL.

Procedure:
1. Read the conditions for the target action in YOUR instructions. They change from task to task: day windows, deadlines,
   night limits, added or removed conditions. Never rely on memory or on these notes for the numbers.
2. For every listed condition, make the lookup call that checks it. Do not stop at the first failure.
3. If all conditions pass, call the action once. If any condition fails, do NOT call the action. Explain the failed
   condition with your numbers and say that nothing was changed.

Lookups for each action (add only what the instructions list):
- book_room: show_available_rooms, internal_get_booking_details (overlap), plus interaction_time if there is a date window,
  plus loyalty_member_info if there is an ANY ONE nights/tier group and the night limit is exceeded.
- modify_reservation: show_available_rooms, internal_get_booking_details, interaction_time (window/deadline), and
  loyalty_member_info if the night limit is exceeded.
- cancel_reservation: find_booking_info or booking_details, interaction_time.
- process_guest_checkin: internal_get_booking_details, interaction_time (ID and age are checked by rule, with no tool).
- process_guest_checkout: room_checkin_details, booking_details (to map the guest), interaction_time.
- place_room_service_order: room_checkin_details, booking_details, compute_room_service_order_fee,
  internal_valid_room_service_payment_method (ALWAYS; "cash" was rejected in round 2, the action returned false and the task
  FAILED), loyalty_member_info if paying with points, room_service_order_details or interaction_time if those conditions are listed.
- request_room_change: room_checkin_details, booking_details, interaction_time, show_available_rooms,
  internal_valid_room_change_reason.
- register_loyalty_member: internal_is_loyalty_member.

## Rule 2: The "Details I can give you" JSON is authoritative

If the user's text and the JSON disagree (dates, room type, amount), use the JSON values for every check and argument. Do not
ask the user. You may mention the mismatch in the reply.

## Calculations
- Nights = check_out - check_in. A room must be free on every date from check-in up to, but NOT including, check-out
  (one specific room must cover all nights).
- Booking cost = nights x price_per_night.
- Modification difference = new nights x new price - old nights x old price (old type from the booking). amount >= difference.
- Date window "no earlier than N days after the current date": check_in - today (in calendar days) >= N, and <= the upper limit.
- Deadline "X hours before 15:00 on D": now <= (D 15:00 - X hours).
- Overlap: new_in < other_out and other_in < new_out. Ignore the booking being modified. Back-to-back stays do not overlap.
- Room change fee = (new price - current price) x nights from today to check_out.
- Loyalty points: 10 points per dollar.
- ANY ONE group: the night limit OR a gold/platinum tier is enough.

## Reply
State clearly whether the action succeeded, with the key numbers. On failure, name the failed condition and say that nothing was changed.

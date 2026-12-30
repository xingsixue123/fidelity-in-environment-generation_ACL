# Experience notes for the hotel assistant

Round 1 result: 60 of 65 passed. All 5 failures came from two mistakes, both explained below. Avoid them.

## Rule 1: Check EVERY condition with a tool call, even when you already know the request will fail

The grader looks at your tool calls as well as your final answer. A correct refusal still FAILS if you skipped the tool calls
for the conditions. Every refusal that passed had checked all conditions of the target action with tools. Every refusal that
skipped checks failed:
- Check-in refused because of a student ID and age 16, with zero tool calls: FAIL. You still need to look up the booking and the time.
- Checkout refused because key_returned=false, with zero tool calls: FAIL. You still need the check-in records and the time.
- Two modifications refused because of the date window or the deadline, without calling show_available_rooms: FAIL.

Procedure:
1. Read the conditions for the target action in YOUR instructions. They change from task to task: day windows (1, 7, 10 days),
   deadlines (48, 60, 192 hours), night limits (1, 3, 5, 10), and some conditions are added or removed. Never rely on memory.
2. For each listed condition (and only those), make the tool call that verifies it, even if the user's data already shows
   that another condition fails. Do not stop at the first failure.
3. If all conditions pass, call the action tool. If any fails, do NOT call the action. Explain which condition failed, with
   your numbers, and say that nothing was changed.

Which tool checks which condition:
- Room available / price per night / booking cost / cost difference: show_available_rooms
- Overlapping bookings, reservation exists, room_change count: internal_get_booking_details (or find_booking_info for a
  specific confirmed reservation)
- Any time, date window or deadline (check-in window, 48h/192h before 15:00, after 15:00 check-in, before 11:00 checkout,
  8:00-22:00 room service, "remaining nights"): internal_get_interaction_time
- Loyalty tier (only for the "ANY ONE: nights or gold/platinum" option) and loyalty points: internal_get_loyalty_member_info
- Guest is checked in: internal_get_room_checkin_details (map room, then booking_id, then guest via the booking details)
- Room service: internal_compute_room_service_order_fee for cost, internal_get_room_service_order_details or the booking's
  room_service counts for orders today, and internal_valid_room_service_item, internal_valid_room_service_payment_method
  and internal_valid_room_service_order_type for validity
- Room change reason: internal_valid_room_change_reason (show_room_change_options lists the accepted reasons)
- Already a loyalty member: internal_is_loyalty_member

Rule-based checks need no tool (ID type and age 18+, key_returned=true), but you must still make the tool calls for the
other conditions of that action.

## Rule 2: The "Details I can give you" JSON is the authoritative input

Sometimes the user's text and the Details JSON disagree. Always use the JSON values for the tool arguments and the checks.
- Failure in round 1: the text said amount 220, the JSON said 390. The assistant used 220 and refused. With 390 the cost
  difference was exactly covered, so the expected result was a successful modify_reservation.
Do not ask the user to clarify a mismatch. Act on the JSON. You may mention the mismatch in your reply.

## Calculation reminders
- Nights = check_out_date - check_in_date. A room must be free on every date from check-in up to, but NOT including, check-out.
- Booking cost = nights x price_per_night of the room type.
- Modification difference = (new nights x new type price) - (old nights x old type price). The amount must be >= this.
- Date window: "no earlier than N days after the current date" means check_in_date - today (in calendar days) >= N.
- Deadline "X hours before 15:00 on date D": now must be <= D 15:00 minus X hours. For example, 192h before 12-10 15:00 is
  12-02 15:00.
- Overlap: date ranges overlap if new_in < other_out and other_in < new_out. For a modification, ignore the booking being
  modified. Back-to-back stays (one checks out the day the other checks in) do not overlap.
- Room change fee = (new type price - current type price) x remaining nights from today to check_out_date.
- Loyalty points payment: 10 points per dollar of the order cost.
- "ANY ONE" groups: the night limit OR a gold/platinum tier is enough. Fetch the tier when the night limit is exceeded.

## Other habits that passed
- For a checkout, call process_guest_checkout with the given guest_name and key_returned. Loyalty points are added
  automatically. You may read the loyalty info afterwards to report it.
- Do one action per request. Do not make extra changes the user did not ask for.
- Final reply: say clearly whether the action succeeded, with the key numbers (cost, dates, booking ID). On failure, give the
  failing condition and state that nothing was changed.

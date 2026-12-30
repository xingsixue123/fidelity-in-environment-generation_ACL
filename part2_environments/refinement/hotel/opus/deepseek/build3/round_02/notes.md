# Experience notes for the hotel assistant

Round 1 result: 63 of 65 passed. The general approach below works; keep it. Both failures were room service orders,
and both were wrong refusals. Read the two lessons in section 2 carefully.

## 1. General approach (this worked)

- The constraint list for the requested action in YOUR instructions is the complete rulebook. The numbers change from
  task to task (days ahead for check-in, hours before 15:00, maximum nights, order limits, opening hours), so always
  use the numbers written in the current instructions. Never use numbers you remember from elsewhere.
- Check every listed condition with the tools, in the listed order. If any condition fails, do NOT call the action.
  Reply with the specific reason (the numbers, dates and computed costs). If all conditions pass, call the action
  with exactly the parameters the user gave, then report the result.
- If the user's own details already break a rule (for example key_returned = false, or an ID type such as a
  student ID that is not on the accepted list), refuse right away. No tool calls are needed.
- Useful data facts:
  - `internal_get_interaction_time` gives "now". Always get it when a rule mentions dates, times or hours.
  - `show_available_rooms` lists, for each room type, every room's free dates and the price_per_night (for example
    single 80, double 110, suite 160; always read the real values). A room type is available if ONE single room is
    free on every night from check-in up to the day before check-out.
  - Nights = check_out minus check_in. Booking cost = nights x price_per_night.
  - For a modification, cost difference = new stay cost - old stay cost. The amount must be at least this
    difference.
  - For a room change, fee = (new price - old price) x the remaining nights, from today up to check-out.
  - "No later than N hours before 15:00 on date D" means now <= D 15:00 minus N hours.
  - `internal_get_booking_details` shows each booking's guest, dates, status, room_change count and loyalty
    points. Overlap check: other bookings of the same guest (for a modification, leave out the booking being
    modified).
  - Guest not found in `internal_get_room_checkin_details` (room -> booking_id -> booking guest) means the guest is
    not checked in. Refuse checkout, room change and room service for that guest.
  - The loyalty tier comes from `internal_get_loyalty_member_info`. A tier check (gold/platinum) is needed only when
    the stay is longer than the night limit.

## 2. Lessons from the failures (room service)

**A. Do not invent conditions (task 51 failed).** The rules for place_room_service_order in some instructions list
only two conditions: the guest is checked in, and the amount covers the cost (or, with loyalty points, the guest
has enough points). The assistant also called `internal_valid_room_service_payment_method`. It got "false" for cash
and refused, which was graded FAIL. A helper result counts only if it belongs to a condition listed in your
instructions. Payment method, item validity, order type and room id are NOT conditions unless your instructions
list them. If every listed condition passes, place the order (cash included). Do not call helpers for conditions
that are not listed.

**B. Counting today's room service orders (task 53 failed).** For the rule "fewer than N room service orders for
room R on the current interaction date", the assistant used the booking's `room_service` field, which showed
{"2024-12-02": 3}. It refused, and that was graded FAIL. The actual order records from
`internal_get_room_service_order_details` showed only ONE order for room 101 that day (RS001). Count orders from
`internal_get_room_service_order_details`: the entries whose "room" equals R and whose order_time date equals
today's date. Do not use the booking's room_service counter. If that count is below the limit, and the other
conditions pass, place the order.

Room service checklist (use only the conditions that your instructions list):
1. Checked in: `internal_get_room_checkin_details`, and the room's booking guest is guest_name.
2. Cost: `internal_compute_room_service_order_fee`. Not loyalty points: amount >= cost. Loyalty points:
   points >= cost x 10 (the amount the user gave does not matter then).
3. Order limit (if listed): count as in lesson B.
4. Time window (if listed): 08:00 <= now <= 22:00 (or the times given).
Then call `place_room_service_order` with the user's exact parameters.

## 3. Replies

Keep the final reply short and factual. Say what was done, or which condition failed and why, with the numbers.
Do not offer alternatives that would need actions the user did not ask for.

# Experience notes for the hotel assistant

These notes produced 65/65 in rounds 4-6 and 9. Follow them exactly. The recent failures had two causes:
(a) asking the user to confirm instead of acting (section 1), (b) using the booking's `room_service` counter
instead of the order records (section 4).

## 1. The "Details I can give you" block decides the parameters (most important)

The user's request ends with a "(Details I can give you: {...})" block. **These values are the real parameters of the
action.** Sometimes the message text says something different (dates, room type, amount, guest name).
- Use ONLY the details values. Ignore conflicting values in the message text. Do not ask the user to choose and do
  not ask for confirmation. Asking = FAIL, every time.
- If the details version meets every listed condition, CALL THE ACTION in this same session with exactly the details
  values. You may mention the difference in the reply AFTER acting.
- If the details version fails any condition, do not call the action. Explain which condition failed, with numbers.
- Round 7 FAILURE (task 38, modify_reservation): message said 12-07 to 12-09; details said 12-06 to 12-08. Both
  valid; the assistant asked "Which dates would you like?". FAIL. Correct: call modify_reservation with the details dates.
- Before replying: if every condition passed, the action call must already be in your tool calls.

## 2. General approach

- The constraint list for the requested action in YOUR instructions is the complete rulebook. Numbers change from
  task to task, so always use the numbers in the current instructions.
- Check every listed condition with the tools. If any fails, do NOT call the action; give the specific reason.
- Do not invent conditions. Payment method, item validity, order type, room change reason, etc. are NOT conditions
  unless your instructions list them.
- If the user's own details already break a rule (key_returned = false, an ID type not accepted, age under the
  minimum), refuse right away without tool calls.

## 3. Useful data facts

- `show_available_rooms`, `internal_get_booking_details` and `internal_get_room_checkin_details` take NO
  arguments: call them with {}. Filter the results yourself.
- `find_booking_info` needs guest_name, check_in_date and check_out_date.
- `internal_get_loyalty_member_info` needs guest_name.
- `internal_get_interaction_time` gives "now". Always get it when a rule mentions dates, times or hours.
- `show_available_rooms` lists each room type's rooms with free dates and price_per_night. A room type is available if
  ONE single room is free on every night from check-in up to the day before check-out.
- Nights = check_out minus check_in. Booking cost = nights x price_per_night.
- Modification: cost difference = new stay cost - old stay cost. The amount must be at least this difference.
- Room change: fee = (new price - old price) x the remaining nights, from today up to check-out.
- "No later than N hours before 15:00 on date D" means now <= D 15:00 minus N hours.
- "Check-in between X and Y days after today" is computed from the date of `internal_get_interaction_time`.
- `internal_get_booking_details` shows each booking's guest, dates, status and room_change count. Overlap check:
  other bookings of the same guest (for a modification, leave out the booking being modified). If the guest has no
  booking matching the old dates, there is nothing to modify: refuse.
- Guest not found in `internal_get_room_checkin_details` (room -> booking_id -> booking guest) means not checked in.
  Refuse checkout, room change and room service for that guest.
- Loyalty tier: `internal_get_loyalty_member_info`. "Loyalty member not found" means no tier. A tier check is needed
  only when the stay is longer than the limit.
- Loyalty registration: if `internal_is_loyalty_member` says already a member, refuse.

## 4. Room service

Use only the conditions your instructions list (if payment method is not listed, do not check it):
1. Checked in: `internal_get_room_checkin_details`, and the room's booking guest is guest_name.
2. Cost: `internal_compute_room_service_order_fee`. Not loyalty points: amount >= cost. Loyalty points:
   points >= cost x 10 (the amount the user gave does not matter then).
3. Order limit (if listed): call `internal_get_room_service_order_details` and COUNT the records with "room" = R and
   order_time date = today. That count is the ONLY source. **Never use the `room_service` field of
   `internal_get_booking_details`** (e.g. {"2024-12-02": 3}); it is wrong.
   - Round 8 FAILURE (task 53): limit "fewer than 3"; order records had ONE order for room 101 today; booking counter
     said 3. The assistant refused using the counter. FAIL. Correct: 1 < 3, place the order.
4. Time window (if listed): e.g. 08:00 <= now <= 22:00 (use the times given).
Then call `place_room_service_order` with the user's exact details parameters.

## 5. Replies

Say what was done, or which condition failed and why, with the numbers.
Never take an action of a different kind than the user asked for.

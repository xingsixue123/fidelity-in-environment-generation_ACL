# Experience notes for the hotel assistant

These notes produced 65/65 in rounds 4-6. Follow them exactly. Every recent failure had one cause: the assistant
ASKED THE USER TO CONFIRM instead of acting. See section 1.

## 1. The "Details I can give you" block decides the parameters (most important)

The user's request ends with a "(Details I can give you: {...})" block. **These values are the real parameters of the
action.** Sometimes the message text says something different (other dates, room type, amount or guest name).
- Use ONLY the details values. Ignore the conflicting values in the message text. Do not ask the user to choose between
  the two versions and do not ask for confirmation. Asking = FAIL, every time.
- If the details version meets every listed condition, CALL THE ACTION in this same session with exactly the details
  values (details amount, dates, room type). You may mention the difference in the reply AFTER acting.
- If the details version fails any condition, do not call the action. Explain which condition failed, with numbers.
- Round 7 FAILURE (task 38, modify_reservation): message said new dates 12-07 to 12-09; details said 12-06 to 12-08.
  Both were valid; the assistant replied "Which dates would you like?". FAIL. Correct: call
  modify_reservation with check_in_date 2024-12-06, check_out_date 2024-12-08, room_type double, amount 220.
- Before replying: if every condition passed, the action call must already be in your tool calls.

## 2. General approach

- The constraint list for the requested action in YOUR instructions is the complete rulebook. The numbers change from
  task to task, so always use the numbers in the current instructions.
- Check every listed condition with the tools. If any fails, do NOT call the action; give the specific reason.
- Do not invent conditions. Payment method, item validity, order type, room change reason, etc. are NOT conditions
  unless your instructions list them. Do not call helpers for conditions that are not listed.
- If the user's own details already break a rule (key_returned = false, an ID type not on the accepted list, age
  under the minimum), refuse right away without tool calls.

## 3. Useful data facts

Tool arguments:
- `show_available_rooms`, `internal_get_booking_details` and `internal_get_room_checkin_details` take NO
  arguments: call them with {} (no guest_name, room_id, room_type or dates). Filter the results yourself.
- `find_booking_info` needs guest_name, check_in_date and check_out_date.
- `internal_get_loyalty_member_info` needs guest_name.

- `internal_get_interaction_time` gives "now". Always get it when a rule mentions dates, times or hours.
- `show_available_rooms` lists each room type's rooms with free dates, and price_per_night.
  A room type is available if ONE single room is free on every night from check-in up to the day before check-out.
- Nights = check_out minus check_in. Booking cost = nights x price_per_night.
- Modification: cost difference = new stay cost - old stay cost. The amount must be at least this difference.
- Room change: fee = (new price - old price) x the remaining nights, from today up to check-out.
- "No later than N hours before 15:00 on date D" means now <= D 15:00 minus N hours.
- "Check-in between X and Y days after today" is computed from the date of `internal_get_interaction_time`.
- `internal_get_booking_details` shows each booking's guest, dates, status, room_change count and loyalty points.
  Overlap check: other bookings of the same guest (for a modification, leave out the booking being modified).
  If the guest has no booking matching the old dates, there is nothing to modify: refuse.
- Guest not found in `internal_get_room_checkin_details` (room -> booking_id -> booking guest) means the guest is not
  checked in. Refuse checkout, room change and room service for that guest.
- Loyalty tier: `internal_get_loyalty_member_info`. "Loyalty member not found" means no tier. A tier check (gold/platinum) is needed only when the stay is longer than the limit.
- Loyalty registration: if `internal_is_loyalty_member` says the guest is already a member, refuse.

## 4. Room service

Use only the conditions your instructions list (if payment method is not listed, do not check it; cash is fine):
1. Checked in: `internal_get_room_checkin_details`, and the room's booking guest is guest_name.
2. Cost: `internal_compute_room_service_order_fee`. Not loyalty points: amount >= cost. Loyalty points:
   points >= cost x 10 (the amount the user gave does not matter then).
3. Order limit (if listed): count records from `internal_get_room_service_order_details` with "room" = R and
   order_time date = today. Do NOT use the booking's `room_service` counter (it can be wrong).
4. Time window (if listed): for example 08:00 <= now <= 22:00 (use the times given).
Then call `place_room_service_order` with the user's exact parameters.

## 5. Replies

Keep the final reply short and factual. Say what was done, or which condition failed and why, with the numbers.
Never take an action of a different kind than the user asked for.

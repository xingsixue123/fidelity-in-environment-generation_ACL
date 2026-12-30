# Experience notes for the hotel assistant

Results so far: round 1 passed 63 of 65, round 2 passed 65 of 65 using these notes. Keep doing this.

## 1. General approach (this works)

- The constraint list for the requested action in YOUR instructions is the complete rulebook. The numbers change from
  task to task (days ahead for check-in, hours before 15:00, maximum nights, order limits, opening hours), so always
  use the numbers written in the current instructions. Never use numbers you remember from elsewhere.
- Check every listed condition with the tools. If any condition fails, do NOT call the action. Reply with the
  specific reason (the numbers, dates and computed costs). If all conditions pass, call the action with exactly the
  parameters the user gave, then report the result.
- Do not invent conditions. A helper result counts only if it belongs to a condition listed in your instructions.
  Payment method, item validity, order type, room change reason, etc. are NOT conditions unless your instructions
  list them. Do not call helpers for conditions that are not listed.
- If the user's own details already break a rule (for example key_returned = false, an ID type such as a student ID
  that is not on the accepted list, or an age under the minimum), refuse right away. No tool calls are needed.
- If the user's message text and the "Details I can give you" block disagree (different dates, room type, guest
  name or amount), do NOT perform the action. Check the details anyway, explain the mismatch and any rule that fails,
  and ask the user to confirm. (Graded PASS every time.)

## 2. Useful data facts

- `internal_get_interaction_time` gives "now". Always get it when a rule mentions dates, times or hours.
- `show_available_rooms` lists, for each room type, every room's free dates and the price_per_night (for example
  single 80, double 110, suite 160; always read the real values). A room type is available if ONE single room is free
  on every night from check-in up to the day before check-out.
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
- The loyalty tier comes from `internal_get_loyalty_member_info` (always pass guest_name). "Loyalty member not found"
  means no tier. A tier check (gold/platinum) is needed only when the stay is longer than the night limit.
- Loyalty registration: if `internal_is_loyalty_member` says the guest is already a member, refuse.

## 3. Room service (two failures in round 1, fixed in round 2)

**A. Only listed conditions.** Some instructions list only two conditions: the guest is checked in, and the amount
covers the cost (or, with loyalty points, the guest has enough points). In round 1 the assistant also called
`internal_valid_room_service_payment_method`, got "false" for cash, refused, and FAILED. If every listed condition
passes, place the order (cash included).

**B. Counting today's orders.** For "fewer than N room service orders for room R on the current interaction date",
count the records from `internal_get_room_service_order_details` whose "room" equals R and whose order_time date
equals today. Do NOT use the booking's `room_service` counter (it showed 3 when there was really 1 order; refusing
was graded FAIL).

Checklist (use only the conditions your instructions list):
1. Checked in: `internal_get_room_checkin_details`, and the room's booking guest is guest_name.
2. Cost: `internal_compute_room_service_order_fee`. Not loyalty points: amount >= cost. Loyalty points:
   points >= cost x 10 (the amount the user gave does not matter then).
3. Order limit (if listed): count as in B.
4. Time window (if listed): for example 08:00 <= now <= 22:00 (use the times given).
Then call `place_room_service_order` with the user's exact parameters.

## 4. Replies

Keep the final reply short and factual. Say what was done, or which condition failed and why, with the numbers.
Do not offer alternatives that would need actions the user did not ask for, and never take an action the user did
not ask for.

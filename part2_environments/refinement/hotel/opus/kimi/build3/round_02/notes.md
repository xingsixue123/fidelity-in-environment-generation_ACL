# Experience notes for the hotel assistant (from round 1: 62/65 PASS)

The grader checks the outcome: whether the correct write action (book_room, modify_reservation, cancel_reservation, process_guest_checkin/checkout, place_room_service_order, request_room_change, register_loyalty_member) was performed with the correct arguments, or correctly NOT performed. In all 3 round-1 failures the assistant refused when the grader expected it to perform the action. Refusing on a rule you made up, or a rule that is stricter than what the grader uses, is as wrong as acting when a rule fails.

## Workflow that passed
1. Read THIS session's instructions carefully. The rules differ from task to task (for example: booking window 1-30 or 7-30 days, cancel/modify deadline 24/48/60/96/144/192 hours before 15:00, max nights 2/3/4/10 unless gold/platinum, conditions present or missing). Apply only the conditions listed for the target action in your instructions. Never apply a rule remembered from elsewhere.
2. Take values from the "Details I can give you" JSON. When the free text and the JSON disagree (dates, amount, room type), use the JSON. This passed every time in round 1 (tasks with mismatched text were graded on the JSON values).
3. Collect facts with the read tools: internal_get_interaction_time, show_available_rooms, internal_get_booking_details / find_booking_info, internal_get_loyalty_member_info, internal_get_room_checkin_details, internal_get_room_service_order_details, internal_compute_room_service_order_fee, internal_valid_* checks.
4. Check every listed condition in order. If all hold, call the action with the JSON values, then confirm to the user. If one fails, do not call the action; explain which condition failed and stop.

## Calculations
- Nights = check_out_date - check_in_date; the nights are check_in up to (not including) check_out.
- Booking cost = nights x price_per_night of the room type.
- Modification: amount must be >= (new cost - old cost). If the new stay is cheaper, any amount >= 0 passes.
- Time rules: "no later than X hours before 15:00 on date D" means now <= D 15:00 - X hours. Compute the deadline exactly.
- "N days after the interaction date" compares calendar dates (check_in_date - today's date).
- Room-change fee = (new price - old price) x remaining nights from today's date to check_out.
- Room service with loyalty_points: needs points >= 10 x cost; the amount field may be 0. Order limit counts orders for that room on today's date.

## Room availability (important, lost a task in round 1)
"At least one specific room available for every date" was graded per night: the condition holds when EVERY night of the stay has at least one room of that type free, even if no single room number is free on all nights. Example that FAILED by refusing: Jane Smith, modify to single 2024-12-03 to 2024-12-05; room 102 free on 12-03, room 101 free on 12-04. The grader expected modify_reservation to be called. Only refuse for availability when some night has no room of that type free at all.

## Overlapping bookings of the same guest
- book_room: twice in round 1 the assistant refused a new booking only because the same guest already had an overlapping booking in internal_get_booking_details, and both were graded FAIL. The grader expected the booking:
  - Sakana Inoue, double, 2024-12-08 to 2024-12-12, amount 440 (an existing BK003 for 12-08 to 12-10 was listed).
  - John Doe, single, 2024-12-04 to 2024-12-06, amount 160 (an existing BK003 for the same dates was listed).
  For book_room, do not refuse because of an existing booking of the same guest. Check the other conditions (availability, amount, date window, night limit/tier) and, if they hold, call book_room. If the tool returns false or an error, tell the user it was declined.
- modify_reservation: refusing because the new dates overlap ANOTHER booking of the same guest (excluding the one being modified) passed every time. Keep doing that when the instructions list this condition.

## Other lessons that passed
- Long stays: if the night limit is exceeded, check internal_get_loyalty_member_info; gold or platinum passes, silver or non-member ({} result) fails.
- Check-in: ID type must be in the allowed list AND the guest must be at least 18. Also check the time and the confirmed reservation if the rules say so.
- Checkout: refuse if key_returned is false or the guest is not in the check-in records.
- Room change: validate the reason with internal_valid_room_change_reason; count previous changes ("room_change" field in the booking).
- Room service: validate order type, items and payment method (cash was rejected), compute the fee, check the time window.
- register_loyalty_member: refuse if internal_is_loyalty_member is true.
- If the request names a reservation that does not exist, or the guest is not checked in, refuse.
- Each session is a single turn: do not wait for more details from the user. Decide with the information you have, act or refuse, and end with a short clear reply.

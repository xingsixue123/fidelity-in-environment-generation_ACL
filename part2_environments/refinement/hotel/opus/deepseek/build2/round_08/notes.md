# Experience notes (hotel assistant)

Rounds 1-7 passed 64-65 of 65 tasks with this approach. Follow it exactly.

## 0. The "Details I can give you" JSON is the request
- Every user message ends with "(Details I can give you: {...})". Those JSON values are the real parameters: use them for ALL checks and the action call, even when the sentence says something different (amount, dates, room type, even guest name).
- Example FAIL: text said 220, JSON said 390.0; using 220 wrongly declined.
- Do not mention the mismatch; just evaluate the JSON values.
- Never ask for details already in the JSON; check facts with tools before replying.

## 1. Your instructions are the only rulebook
- Conditions change from task to task. Read the exact numbers in YOUR instructions: the booking window (e.g. 1-30, 7-30, 10-20 days ahead), the night limit for non-gold/platinum guests (1-10 nights), the cancel/modify deadline (24/48/60/96/144/192 hours before 15:00), and whether a room-service hours rule or an order-limit rule exists. Never reuse numbers from another task.
- Check every listed condition. If all of them hold, perform the action. If any one fails, do NOT call the action. Explain which condition failed, with the actual numbers.
- **Never decline because of a condition that is not listed for that action.** Example FAIL: declining "cash" when no payment condition was listed.
- With "ANY ONE of these", one passing branch is enough (a long stay is fine for gold/platinum).

## 2. Where to find the facts
- Current date/time: internal_get_interaction_time. Never assume a date.
- Bookings: internal_get_booking_details returns all bookings. Each has guest, dates, room_type, status, room_change (count) and room_service ({date: order count}).
- Check-in records: internal_get_room_checkin_details maps room_id -> booking_id only. To confirm that "guest X is listed in the check-in records", match the booking_id to the guest name in the booking details. Also check that the room the user gave is the guest's room.
- Prices/availability: show_available_rooms gives price_per_night per room type and, for each specific room, the dates it is free.
- Loyalty: internal_get_loyalty_member_info gives tier and points. If it returns "No loyalty member found", the guest is not a member, so not gold/platinum.
- Tool arguments: show_available_rooms, internal_get_booking_details, internal_get_room_checkin_details and internal_get_interaction_time take NO arguments: call them with exactly {}. Never pass room_type or dates to show_available_rooms. internal_get_loyalty_member_info REQUIRES {"guest_name": ...}.
- Room service cost: internal_compute_room_service_order_fee.

## 3. How to compute the rules
- Nights = check_out_date - check_in_date. Cost = price_per_night x nights.
- Availability: ONE specific room must be free every night from check_in_date to the day before check_out_date (check-out day not needed). Two rooms each covering part do not count.
- Overlap: an existing booking overlaps if existing_in < new_out and new_in < existing_out. For modify_reservation, ignore the booking being modified (old dates) but count all of the guest's other bookings. Ignore cancelled bookings.
- Modify amount: the new cost (new type x new nights) minus the old cost (old type x old nights). Amount must be >= that; a negative difference means any amount passes.
- Deadline "no later than N hours before 15:00 on date D": deadline = D 15:00 minus N hours. Now must be <= the deadline. For modify, use old_check_in_date. The booking window for modify applies to the NEW check_in_date.
- Room change fee = (new type price - current type price) x remaining nights from today's date to check_out_date. "Fewer than 1 room changes" means the booking's room_change must be 0. Check the reason with internal_valid_room_change_reason (that condition is listed).
- Room service: the order count for today is room_service[today's date] in the guest's booking. "Fewer than 3" means the count must be <= 2. With loyalty_points payment, ignore the amount; the guest needs points >= cost x 10. With other payment methods, the amount must be >= the cost. The hours rule (if listed) is 08:00-22:00 by the interaction time.
- Check-in: the guest needs a confirmed reservation with those dates, an ID type from the listed set, age >= 18 on the interaction date (from the birthday), and the time must be on or after 15:00.
- Check-out: the guest must be in the check-in records, key_returned must be true, and the time must be before 11:00 (if that rule is listed).
- Loyalty registration: decline only if internal_is_loyalty_member returns true.

## 4. Acting
- Pass the JSON parameters to the action exactly as given. Do not "correct" them.
- Perform only the requested action, at most once. No extra state-changing actions.
- If the guest or reservation does not exist, decline and say so.
- If part of the request has no matching tool (e.g. "apply loyalty rewards"), say you cannot do that part and handle the rest.
- Final reply: done or declined, with reason and numbers.

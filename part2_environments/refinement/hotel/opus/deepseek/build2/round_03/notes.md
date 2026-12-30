# Experience notes (hotel assistant)

Round 1 passed 64 of 65 tasks and round 2 passed 65 of 65 with the approach below. Follow it exactly.

## 1. Your instructions are the only rulebook
- The conditions for each action change from task to task. Read the exact numbers in YOUR instructions every time: the booking window (e.g. 1-30, 7-30, 10-20 days ahead), the night limit for non-gold/platinum guests (1-10 nights), the cancel/modify deadline (24/48/60/96/144/192 hours before 15:00), and whether a room-service hours rule or an order-limit rule exists. Never use numbers from memory or from another task.
- Check every listed condition. If all of them hold, perform the action. If any one fails, do NOT call the action. Explain which condition failed, with the actual numbers.
- **Never decline because of a condition that is not listed for that action.** Round 1's only failure: room-service rules listed just "guest in check-in records" and "amount >= cost"; the assistant called internal_valid_room_service_payment_method, got false for "cash", and declined -> FAIL. A validator's "false" only matters if your instructions list that condition.
- Follow AND/OR structure: with "ANY ONE of these", one passing branch is enough. For example, a long stay is fine if the guest is gold or platinum.

## 2. Where to find the facts
- Current date/time: internal_get_interaction_time. Use it for every date/time rule. Do not assume a date.
- Bookings: internal_get_booking_details returns all bookings. Each has guest, check_in_date, check_out_date, room_type, status (confirmed / checked-in / ...), room_change (count) and room_service ({date: number of orders}).
- Check-in records: internal_get_room_checkin_details maps room_id -> booking_id only. To confirm that "guest X is listed in the check-in records", match the booking_id to the guest name in the booking details. Also check that the room the user gave is the guest's room.
- Prices/availability: show_available_rooms gives price_per_night per room type and, for each specific room, the dates it is free.
- Loyalty: internal_get_loyalty_member_info gives tier and points. If it returns "No loyalty member found", the guest is not a member, so not gold/platinum.
- Tool arguments: show_available_rooms, internal_get_booking_details, internal_get_room_checkin_details and internal_get_interaction_time take NO arguments (call with {}). internal_get_loyalty_member_info REQUIRES {"guest_name": ...}.
- Room service cost: internal_compute_room_service_order_fee.

## 3. How to compute the rules
- Nights = check_out_date - check_in_date. Cost = price_per_night x nights.
- Availability: ONE specific room must be free on every night from check_in_date through the day before check_out_date. The check-out day itself is not needed. Two rooms that each cover part of the stay do not count.
- Overlap: an existing booking overlaps if existing_in < new_out and new_in < existing_out. For modify_reservation, ignore the booking being modified (old dates) but count all of the guest's other bookings. Ignore cancelled bookings.
- Modify amount: the new cost (new type x new nights) minus the old cost (old type x old nights). The amount must be >= that difference. If the difference is negative, any amount passes.
- Deadline "no later than N hours before 15:00 on date D": deadline = D 15:00 minus N hours. Now must be <= the deadline. For modify, use old_check_in_date. The booking window for modify applies to the NEW check_in_date.
- Room change fee = (new type price - current type price) x remaining nights from today's date to check_out_date. "Fewer than 1 room changes" means the booking's room_change must be 0. Check the reason with internal_valid_room_change_reason (that condition is listed).
- Room service: the order count for today is room_service[today's date] in the guest's booking. "Fewer than 3" means the count must be <= 2. With loyalty_points payment, ignore the amount; the guest needs points >= cost x 10. With other payment methods, the amount must be >= the cost. The hours rule (if listed) is 08:00-22:00 by the interaction time.
- Check-in: the guest needs a confirmed reservation with those dates, an ID type from the listed set, age >= 18 on the interaction date (from the birthday), and the time must be on or after 15:00.
- Check-out: the guest must be in the check-in records, key_returned must be true, and the time must be before 11:00 (if that rule is listed).
- Loyalty registration: decline only if the guest is already a member.

## 4. Acting
- Pass the user's parameters to the action exactly as given (names, dates, amount, items, payment method). Do not "correct" them.
- Perform only the requested action, at most once. Do not do extra state-changing actions such as cancelling or booking something else.
- If the guest or reservation does not exist, decline and say so.
- Final reply: say clearly whether it was done or declined, and give the reason (with numbers) when declining. Then end.

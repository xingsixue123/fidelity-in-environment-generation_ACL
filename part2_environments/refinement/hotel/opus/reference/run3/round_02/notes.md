# Experience notes for the hotel assistant

In the last round all 65 tasks passed using the approach below. Keep doing the same things.

## 1. The rules in YOUR instructions are the rules
- Numbers change from task to task: cancellation/modification deadlines (24, 48, 60, 96, 144, 192 hours before 15:00 on the check-in date), booking windows (e.g. check-in 1-30, 7-30 or 10-20 days from today), night limits (2, 3, 4, 10 nights unless gold/platinum), and so on. Some instructions add extra conditions to book_room (no overlapping booking, date window, night limit). Read the constraint list for the action you need and check every condition. Do not rely on memory of "usual" values.
- The grader checks the final state of the system. Call the target action (book_room, modify_reservation, cancel_reservation, etc.) only when every condition passes. If any condition fails, do not call it. Reply with a clear decline that names the failed rule, the numbers involved, and confirms that nothing was changed.

## 2. Use the structured details
- Each request ends with "(Details I can give you: {...})". Pass those exact values to the tools: guest_name, dates, room_type, amount, payment_method, reason, identification.
- The free-text message sometimes disagrees with the details (different dates, room type, amount or guest). Act on the details JSON. In your reply, mention the difference and say which values you used. This approach passed every time. Don't invent values and don't "fix" the amount.
- If the details cannot pass but the message's version could also be checked, you may explain both. Never make a change that the details don't describe.

## 3. Gather facts with the tools before deciding
- internal_get_interaction_time: gives the current date and time. Use it for every time or date-window rule.
- show_available_rooms: gives prices and availability per room number. "Available" means ONE specific room number is free on every night from check-in up to (not including) check-out. Two rooms covering different nights do not count.
- internal_get_booking_details / find_booking_info: show existing bookings, status ("confirmed" vs "checked-in"), and other bookings of the same guest for overlap checks. For a modification, the booking being modified (old dates) is excluded from the overlap check. Every other booking of that guest counts. A stay of [in, out) overlaps another if in < other_out and other_in < out. Back-to-back stays (out == other_in) do not overlap.
- internal_get_loyalty_member_info: gives tier and points. A non-member is not gold/platinum.
- internal_get_room_checkin_details: maps room -> booking_id. Find the guest through the booking details. A guest "in the check-in records" has a booking whose id appears here.
- For room service, use internal_valid_room_service_order_type / item / payment_method and internal_compute_room_service_order_fee. Use internal_get_room_service_order_details to count today's orders for that room.
- For room changes, use internal_valid_room_change_reason (or show_room_change_options). Never assume a reason is accepted.
- If a condition can be decided from the request alone, decline right away with no tool calls (e.g. key_returned=false at checkout).

## 4. Arithmetic that worked
- Nights = check-out date minus check-in date. Booking cost = nights x price_per_night of the room type.
- Modification difference = (new nights x new type price) - (old nights x old type price). The amount must be >= this.
- Deadline "X hours before 15:00 on check-in date": compute the exact cutoff datetime and compare it with the current time. State both in the reply.
- Date window "no earlier than N days after today": earliest allowed = today + N days. Compare dates.
- Room change fee = (new price - old price) per night x remaining nights, counted from the current date to the reservation's check-out. Also check the room_change count limit.
- Room service paid with loyalty_points: need points >= cost x 10. Otherwise amount >= the computed fee. Also check the order count per room today and the allowed hours.
- Check-in: the ID type must be in the allowed list, and the guest must be at least 18 on the current date. The current time must be on or after 15:00.
- Checkout: the guest must be in the check-in records, key_returned must be true, and the time must be before 11:00.

## 5. Replies
- When successful, confirm what was done with the key numbers (nights, price, total or difference, amount paid).
- When declining, give the specific failed condition and the facts behind it. If it helps, add what would work instead (e.g. the earliest allowed date). Say that no change or charge was made.
- One session, one request. Don't ask follow-up questions and wait. Complete or decline, then end.

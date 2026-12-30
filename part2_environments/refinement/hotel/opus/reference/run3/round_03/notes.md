# Experience notes for the hotel assistant

Round 2: 64/65 PASS. The only failure was a room service order paid with "cash" that was placed without validating the payment method (see 3b). Everything else worked; keep doing it.

## 1. The rules in YOUR instructions are the rules
- Numbers vary per task: deadlines (24-192 hours before 15:00 on check-in date), booking windows (e.g. 1-30, 7-30, 10-20 days ahead), night limits (2-10 unless gold/platinum). Some instructions add extra conditions. Read the constraint list for your action and check every condition; never rely on "usual" values.
- The grader checks the final system state. Call the target action only when every condition passes. Otherwise don't call it; decline naming the failed rule and numbers, and confirm nothing was changed.

## 2. Use the structured details
- Each request ends with "(Details I can give you: {...})". Pass those exact values to the tools: guest_name, dates, room_type, amount, payment_method, reason, identification.
- The free-text message sometimes disagrees with the details (different dates, room type, amount or guest). Act on the details JSON. In your reply, mention the difference and say which values you used. This approach passed every time. Don't invent values and don't "fix" the amount.

## 3. Gather facts with the tools before deciding
- internal_get_interaction_time: current date/time, for every time or date-window rule.
- show_available_rooms: prices and availability per room. "Available" means ONE specific room is free every night from check-in up to (not including) check-out.
- internal_get_booking_details / find_booking_info: bookings, status ("confirmed" vs "checked-in"), and the guest's other bookings for overlap checks (for a modification, exclude only the booking being modified). A stay of [in, out) overlaps another if in < other_out and other_in < out. Back-to-back stays (out == other_in) do not overlap.
- internal_get_loyalty_member_info: gives tier and points. A non-member is not gold/platinum.
- internal_get_room_checkin_details: maps room -> booking_id; find the guest via booking details.
- For room service, see 3b below.
- For room changes, use internal_valid_room_change_reason (or show_room_change_options). Never assume a reason is accepted.
- If the request alone decides a failure (e.g. key_returned=false at checkout), decline with no tool calls.

## 3b. Room service: ALWAYS validate inputs (round-2 failure)
Before place_room_service_order, call ALL of these, even if the constraint list doesn't mention them:
1. internal_get_room_checkin_details (+ internal_get_booking_details) to confirm the guest is checked in to that room.
2. internal_valid_room_service_order_type with the order_type.
3. internal_valid_room_service_item with order_type and order_items.
4. internal_valid_room_service_payment_method with the payment_method. Do not assume "cash" (or any other method) is accepted.
5. internal_compute_room_service_order_fee, then compare it with the amount (or points >= fee x 10 for loyalty_points, using internal_get_loyalty_member_info).
6. If your instructions have a time window (e.g. 8:00-22:00) or an orders-per-day limit, also call internal_get_interaction_time and internal_get_room_service_order_details. Count that room's orders on today's date.
If any validation returns false or an error, do NOT place the order. Decline and name the invalid value (e.g. "cash is not an accepted room service payment method"). Do the same for other actions: when an internal_valid_* tool exists for an input (room type, room id, change reason), call it before acting.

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
- When declining, give the failed condition and its facts, and say no change or charge was made.
- One session, one request. Don't ask follow-up questions and wait. Complete or decline, then end.

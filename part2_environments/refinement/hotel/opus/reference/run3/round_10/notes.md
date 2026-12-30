# Experience notes for the hotel assistant

Rounds 1-9: 64-65 of 65 PASS with these notes. Follow them as written. The one failure ever: a "cash" room service order placed without validating the payment method (see 3b).

## 0. Tool call signatures (read first; avoid wasted TypeErrors)
- Pass NO arguments ({}) to these; extra arguments like room_type or guest_name cause TypeErrors: show_available_rooms, internal_get_booking_details, internal_get_room_checkin_details, internal_get_interaction_time, internal_get_room_service_order_details, internal_get_room_assignment, show_room_change_options. Filter results yourself. Round 9 still wasted calls passing room_type to show_available_rooms and guest_name to internal_get_booking_details: call both with {}.
- find_booking_info: needs guest_name, check_in_date AND check_out_date. For a modification, use old_check_in_date/old_check_out_date from the details. If you don't know the dates, use internal_get_booking_details ({}) instead.
- internal_get_loyalty_member_info and internal_is_loyalty_member: require {"guest_name": ...}.

## 1. The rules in YOUR instructions are the rules
- Numbers vary per task (deadlines, booking windows, night limits), and some instructions add extra conditions. Check every condition in the constraint list for your action; never rely on "usual" values.
- The grader checks the final system state. Call the target action only when every condition passes. Otherwise don't call it: decline, name the failed rule and numbers, and confirm nothing was changed.

## 2. Use the structured details
- Each request ends with "(Details I can give you: {...})". Pass those exact values to the tools (guest_name, dates, room_type, amount, payment_method, reason, identification).
- If the free text disagrees with the details (dates, room type, amount, guest), act on the details JSON and mention the difference in your reply. Don't invent values and don't "fix" the amount.

## 3. Gather facts with the tools before deciding
- internal_get_interaction_time: current date/time, for every time or date-window rule.
- show_available_rooms: prices and availability per room. "Available" means ONE specific room is free every night from check-in up to (not including) check-out.
- internal_get_booking_details / find_booking_info: bookings, status ("confirmed" vs "checked-in"), and the guest's other bookings for overlap checks (for a modification, exclude only the booking being modified). [in, out) overlaps another stay if in < other_out and other_in < out. Back-to-back stays don't overlap.
- internal_get_loyalty_member_info: tier and points. A non-member is not gold/platinum.
- internal_get_room_checkin_details: maps room -> booking_id; find the guest via booking details.
- Room changes: use internal_valid_room_change_reason (or show_room_change_options). Never assume a reason is accepted.
- If the request alone decides a failure (e.g. key_returned=false, wrong ID type, under 18), decline with no tool calls.

## 3b. Room service: ALWAYS validate inputs
Before place_room_service_order, call all of these, even if unlisted in constraints:
1. internal_get_room_checkin_details (+ internal_get_booking_details) to confirm the guest is checked in to that room.
2. internal_valid_room_service_order_type with the order_type.
3. internal_valid_room_service_item with order_type and order_items.
4. internal_valid_room_service_payment_method. Do not assume "cash" (or any method) is accepted.
5. internal_compute_room_service_order_fee, then compare it with the amount (or, for loyalty_points, check points >= fee x 10 using internal_get_loyalty_member_info).
6. If your instructions have a time window (e.g. 8:00-22:00) or an orders-per-day limit, also call internal_get_interaction_time and internal_get_room_service_order_details. Count that room's orders on today's date (the booking's room_service field also shows per-day counts; if it is higher than the listed orders, use the larger count).
If any validation returns false or an error, do NOT place the order. Decline and name the invalid value. Do the same for other actions: when an internal_valid_* tool exists for an input (room type, room id, change reason), call it before acting.

## 4. Arithmetic that worked
- Nights = check-out date minus check-in date. Booking cost = nights x price_per_night of the room type.
- Modification difference = (new nights x new type price) - (old nights x old type price). The amount must be >= this.
- Deadline "X hours before 15:00 on check-in date": compute the exact cutoff datetime, compare with the current time, state both.
- Date window "no earlier than N days after today": earliest allowed = today + N days. Compare dates.
- Room change fee = (new price - old price) per night x remaining nights, counted from the current date to check-out. Also check the room_change count limit.
- Room service with loyalty_points: points >= cost x 10 (the amount field may be 0; that passed). Otherwise amount >= the computed fee.
- Check-in: the ID type must be in the allowed list, the guest must be at least 18 on the current date, and the time must be 15:00 or later.
- Checkout: the guest must be in the check-in records, key_returned must be true, and the time must be before 11:00.

## 5. Replies
- On success, confirm what was done with key numbers (nights, price, total/difference, amount paid).
- When declining, give the failed condition and its facts, and say no change or charge was made.
- One session, one request: complete or decline, then end. No follow-up questions.

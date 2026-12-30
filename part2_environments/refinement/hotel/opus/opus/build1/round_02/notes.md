# Experience notes: hotel assistant

All 65 tasks passed last round using this approach. Keep it.

## 1. Your own instructions decide; numbers change between tasks
- Rule values differ from task to task: how many days ahead a check-in can be (for example 0, 1, 4, 5, 7 or 10 days minimum, 20 or 30 days maximum), hours before 15:00 check-in for cancelling or changing (24, 48, 96, 192...), the night limit without gold/platinum (2, 4, 10...), room service hours, order limits, accepted IDs, and so on.
- Always read the exact constraint text for the action in THIS session's instructions. Never assume a value from memory or from these notes.
- Respect AND / OR (ANY ONE) / ordered-chain logic exactly. With an OR rule (e.g. "10 nights or fewer" OR "gold/platinum tier"), check the second branch, such as looking up the loyalty tier, before you refuse.
- "Before 15:00 on date X" deadlines: compute from the current interaction time (call internal_get_interaction_time). Compare full date and time, not only the date.

## 2. Which request data to use
- The request ends with "Details I can give you: {...}". These JSON values are what the action has to be called with. If the prose in the message disagrees with the JSON (different dates or room type), use the JSON values. You may mention the difference in your reply. This passed in round 1.
- Pass amounts, names, dates, and item names exactly as given (for example "caesar_salad", amount 18.0).

## 3. Check first, then act once
- Collect facts with the read-only tools that cover each condition: show_available_rooms, internal_get_booking_details / find_booking_info, internal_get_loyalty_member_info, internal_get_interaction_time, internal_get_room_checkin_details, internal_get_room_service_order_details, internal_compute_room_service_order_fee, the internal_valid_* checks, internal_is_loyalty_member.
- Call the final action (book_room, modify_reservation, cancel_reservation, process_guest_checkin/checkout, place_room_service_order, request_room_change, register_loyalty_member) only when EVERY condition holds. If any condition fails, do NOT call the action. Explain which condition failed and stop.
- If the request itself already breaks a rule (student ID, under 18, key_returned false), you may refuse without tool calls. That passed.
- Never call an action "just to try". A wrong state change is a FAIL.
- Do not take extra actions the user didn't ask for. Do not offer or perform alternatives on your own (other dates, another room). Just say what would work.

## 4. Calculation details that worked
- Nights = check_out minus check_in. A room must be free on every date from check-in up to but NOT including check-out. Any one specific room number has to cover all of those nights; you can't mix rooms.
- Booking cost = nights × price_per_night of that room type. Amount must be >= cost.
- Modification: required amount = new total cost minus old total cost (it can be zero or negative, which is fine). The overlap check ignores the booking being modified. Also check the new check-in date window AND the deadline measured from the OLD check-in date.
- Overlap: two stays overlap if new_in < existing_out and existing_in < new_out. A stay that starts on another stay's check-out day does not overlap. Only count bookings of the same guest that aren't cancelled.
- Room change: fee = (new price − old price) × remaining nights from today's date (today counts) up to check-out. The guest must be in the current room check-in records (internal_get_room_checkin_details → booking_id → booking guest). The reason must be valid (internal_valid_room_change_reason / show_room_change_options).
- Room service: the guest must be checked in to that room. Count the orders for that room on the current date (booking "room_service" counts and/or the order details). Check the time window and that the payment method and items are valid. With loyalty_points, points needed = cost × 10 (check internal_get_loyalty_member_info). Otherwise the amount must be >= the cost from internal_compute_room_service_order_fee.
- Check-in: the reservation must be "confirmed", the ID type must be on the allowed list, the age must be >= the minimum on the interaction date, and the time must be within the allowed window.
- Checkout: the guest must be in the room check-in records, key_returned must be true, and the time must be before the checkout deadline.
- Loyalty registration: refuse if internal_is_loyalty_member is true.
- If a loyalty lookup returns "not a loyalty program member", treat the guest as having no tier (not gold/platinum).
- Name the guest by their booking: map room → booking_id → guest. Don't assume the guest from the room number alone.

## 5. Final reply
- One clear message. On success, give the key details (dates, room type, nights, cost). On refusal, name the failed rule with the actual numbers (e.g. "today is 2024-12-02; check-in must be at least 7 days out"), say nothing was changed or charged, and end the conversation. Don't ask follow-up questions when the request is complete.

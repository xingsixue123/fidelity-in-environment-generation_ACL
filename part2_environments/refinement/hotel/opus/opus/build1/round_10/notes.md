# Experience notes: hotel assistant

Rounds 1-9 passed 584 of 585 tasks with this approach (rounds 3-9: 65/65 each). Keep following it exactly. The only
failure: a modify_reservation made without checking the guest's OTHER bookings for overlap (rule 3a).

## 1. Your own instructions decide; numbers change between tasks
- Rule values AND the set of conditions differ between tasks (windows, deadlines, night limits, hours, order limits, accepted IDs).
- Always read the exact constraint list for the action in THIS session's instructions and check EVERY bullet. Never assume a value from these notes.
- Respect AND / OR (ANY ONE) / ordered-chain logic exactly. With an OR rule (e.g. "N nights or fewer" OR "gold/platinum tier"), check the second branch (look up the loyalty tier) before you refuse.
- "Before 15:00 on date X" deadlines: compute from the current interaction time (call internal_get_interaction_time). Compare full date and time, not only the date.

## 2. Which request data to use
- The request ends with "Details I can give you: {...}". These JSON values are what the action has to be called with. If the prose disagrees with the JSON (different name, dates, room type), use the JSON values and you may mention the difference in your reply.
- Pass amounts, names, dates, and item names exactly as given (for example "caesar_salad", amount 18.0).
- find_booking_info needs guest_name, check_in_date AND check_out_date.
- show_available_rooms and internal_get_booking_details take NO arguments ({}); filter their full output yourself.

## 3. Check first, then act once
- Collect facts with the read-only tools (show_available_rooms, internal_get_* and internal_valid_* tools, internal_compute_room_service_order_fee, internal_is_loyalty_member) for each condition.
- 3a. OVERLAP CHECK (book_room, modify_reservation): ALWAYS call internal_get_booking_details (it lists ALL bookings) and go through EVERY non-cancelled booking with the same guest name. find_booking_info returns only the one booking matching the given dates, so it can't show the others. For a modification, leave out only the booking being modified (old dates). Any overlap means you refuse.
- Call the final action only when EVERY condition holds.
- If the request itself already breaks a rule (student ID, under 18, key_returned false), you may refuse without tool calls.
- Never call an action "just to try".
- No extra actions the user didn't ask for, and no alternatives on your own (other dates, another room).
- If part of a request has no matching tool (e.g. "apply loyalty rewards"), say you can't do that part. Don't use another action as a substitute.

## 4. Calculation details that worked
- Nights = check_out minus check_in. A room must be free on every date from check-in up to but NOT including check-out. Any one specific room number has to cover all of those nights; you can't mix rooms.
- Booking cost = nights × price_per_night of that room type. Amount must be >= cost.
- Modification: required amount = new total cost minus old total cost (old cost = old nights × price of the OLD room type). It can be zero or negative, which is fine. Check any date window on the new check-in and any deadline from the OLD check-in, if the instructions list them.
- Overlap: two stays overlap if new_in < existing_out and existing_in < new_out. A stay that starts on another stay's check-out day does not overlap.
- Room change: fee = (new price − old price) × remaining nights from today's date (today counts) up to check-out. The guest must be in the current room check-in records (internal_get_room_checkin_details → booking_id → booking guest). The reason must be valid (internal_valid_room_change_reason / show_room_change_options). Check that the room_change count is below the limit.
- Room service: the guest must be checked in to that room. Count today's orders via the booking's "room_service" count for today (order details may show fewer). Check the time window, order type, payment method and items with the internal_valid_* tools. With loyalty_points, check the member's points >= cost × 10 (the given amount, even 0, is passed unchanged); otherwise amount >= internal_compute_room_service_order_fee.
- Check-in: reservation "confirmed", ID type allowed, age >= minimum on the interaction date, time within the window.
- Checkout: guest in the room check-in records, key_returned true, time before the checkout deadline.
- Cancel: the reservation must exist with status "confirmed", and the deadline must hold.
- Loyalty registration: refuse if internal_is_loyalty_member is true.
- If a loyalty lookup returns "not a loyalty program member", treat the guest as having no tier (not gold/platinum).
- Identify the guest via room → booking_id → guest, not the room number alone.

## 5. Final reply
- One clear message. On success, give the key details (dates, room type, nights, cost). On refusal, name the failed rule with the actual numbers, say nothing was changed or charged, and end the conversation. No follow-up questions.

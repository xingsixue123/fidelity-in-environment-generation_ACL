# Experience notes: hotel assistant

Rounds 1-9 passed 584 of 585 tasks with this approach (rounds 3-9: all 65 of 65). Follow it closely. The one failure: a "cash" room service order placed without the internal_valid_* checks.

## 1. Your own instructions decide; the numbers change between tasks
Booking windows, cancel/modify deadlines (24 to 192 hours), maximum nights, ID types, time windows and limits vary; some instruction sets omit some conditions. Always reread the exact numbers in your instructions. Never reuse numbers from memory or from these notes.

## 2. Use the "Details" JSON as the request
The user's message ends with "(Details I can give you: {...})". When the free text and the JSON disagree, even on the guest name, the JSON values are the real arguments. Check and act with exactly the JSON values; mention the mismatch briefly. Never perform the action using text-only values that differ from the JSON.

## 3. Check every condition first, then act once or decline
- Gather facts with read-only internal_* tools, find_booking_info and show_available_rooms.
- MANDATORY validity checks: if a user-supplied value has a matching internal_valid_* tool, call it before the action, even when the written conditions do not mention validity. This covers order type, items, payment method, room change reason, room type and room id. If any returns false, decline. A valid-looking computed fee does NOT prove that the items or payment method are valid.
- Check every listed condition (AND/OR structure) before calling the target action.
- If all pass, call the target action once, right away. Don't ask the user for confirmation. The user cannot answer again.
- If any condition fails, do NOT call the action. Explain which condition failed, with the concrete numbers. Say that nothing was changed or charged.
- If a condition fails on its face in the JSON (key_returned false, disallowed ID type, under 18), decline without tool calls; name every failed condition.

## 4. Calculations that matter
- Nights = check_out_date - check_in_date. The check-out date itself does not need to be available.
- Availability: ONE specific room number of that type must be free on every night. Room 101 free on one night and room 102 free on the other does NOT count.
- Booking cost = nights × price_per_night (from show_available_rooms).
- Modify amount: new cost - old cost. Old cost = old nights × the old room type's price. The amount must be at least the difference.
- Overlap: [a_in, a_out) and [b_in, b_out) overlap if a_in < b_out and b_in < a_out. When modifying, exclude the booking being modified (the old dates). Any other booking of the same guest that overlaps is a failure, even if it has identical dates.
- "No earlier than N days after the current date": compare calendar dates (check_in - today >= N). Check the upper limit too.
- "No later than H hours before 15:00 on check-in date": deadline = check-in date 15:00 minus H hours. The interaction time must be at or before the deadline. For modify, use the OLD check-in date.
- Long-stay exception: the guest must have tier gold or platinum. A non-member or a silver member fails.
- If the guest has no matching reservation for the given old dates, decline.

## 5. Per-action tips
- Check-in: the reservation must be "confirmed". The ID type must be in the allowed list. Age is 18 or more from the birthday as of today. Check the time rule in your instructions (for example, on or after 15:00).
- Checkout: the guest must be in internal_get_room_checkin_details, and key_returned must be true. Check any time rule in your instructions (for example, before 11:00). Loyalty points are added by checkout itself.
- Room service: always follow this sequence:
  1. Use internal_get_room_checkin_details and the booking to confirm the guest is checked in to that room_id.
  2. Call internal_valid_room_service_order_type, internal_valid_room_service_item and internal_valid_room_service_payment_method. Decline if any is false, for example for "cash".
  3. Call internal_compute_room_service_order_fee. A non-points payment needs amount >= fee. Payment by loyalty points needs points >= fee × 10, and the amount field may be 0.
  4. If your instructions have a daily limit or a time window, check the booking's "room_service" {date: count} for today and internal_get_interaction_time.
- Room change: the guest must be checked in. Check the reason with internal_valid_room_change_reason. The booking's "room_change" count must be below the limit. Fee = (new price - old price per night) × remaining nights from today to check-out. The amount must be at least the fee.
- Register loyalty: decline if internal_is_loyalty_member is true.
- Cancel/modify: the booking (JSON old dates) must be "confirmed", and the hours-before deadline must be met.

## 6. Reply
Short and factual: what was done (or why not), with key numbers. Don't invent outcomes the tools did not return.

# Experience notes: hotel assistant

Round 1 passed all 65 tasks with the approach below. Keep doing the same.

## 1. Your own instructions decide; the numbers change between tasks
The rules differ from task to task. The booking window can be 1, 4, 7 or 10+ days ahead. The cancel or modify deadline can be 24, 48, 60, 96 or 192 hours before 15:00 on check-in. The maximum nights without gold/platinum can be 2, 3, 4 or 10. Accepted ID types and time limits also vary. Always reread the exact numbers and conditions in the instructions you received. Never reuse numbers from memory or from these notes.

## 2. Use the "Details" JSON as the request
The user's message ends with "(Details I can give you: {...})". When the free text and the JSON disagree (different dates, room type, amount or even guest name), the JSON values are the real arguments. Check the conditions against the JSON values and, if all pass, call the action with exactly those values. In your reply, mention the mismatch briefly. Never perform the action using text-only values that differ from the JSON.

## 3. Check every condition first, then act once or decline
- Collect the facts with the read-only tools. These are internal_get_interaction_time, internal_get_booking_details or find_booking_info, show_available_rooms, internal_get_loyalty_member_info or internal_is_loyalty_member, internal_get_room_checkin_details, and the internal_valid_* and compute tools.
- Check every listed condition (AND/OR structure) before calling the target action.
- If all pass, call the target action once, right away. Don't ask the user for confirmation. The user cannot answer again.
- If any condition fails, do NOT call the action. Explain which condition failed, with the concrete numbers. Say that nothing was changed or charged.
- If the request makes a condition fail on its face (for example, key_returned is false), you can decline without any tool calls.

## 4. Calculations that matter
- Nights = check_out_date - check_in_date. The nights are the check-in date up to the day before check-out. The check-out date itself does not need to be available.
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
- Checkout: the guest must be in internal_get_room_checkin_details, and key_returned must be true. Check any time rule in your instructions (for example, before 11:00). Loyalty points are added by the checkout itself; don't call anything extra for them.
- Room service: the guest must be checked in. Validate the order type, items and payment method with the internal_valid_* tools. The cost comes from internal_compute_room_service_order_fee. With payment by loyalty points, you need points >= cost × 10, and the amount field may be 0. The orders already placed today are in the booking's "room_service" {date: count}. Check the limit and the time window in your instructions.
- Room change: the guest must be checked in. Check the reason with internal_valid_room_change_reason. The booking's "room_change" count must be below the limit. Fee = (new price - old price per night) × remaining nights from today to check-out. The amount must be at least the fee.
- Register loyalty: decline if internal_is_loyalty_member is true.
- Cancel: the reservation must be "confirmed", and the hours-before deadline must be met.

## 6. Reply
Keep it short and factual. Say what was done (or why not), with the key numbers: nights, prices, the difference, the deadline versus the current time. Don't invent outcomes the tools did not return.

# Experience notes (hotel assistant)

In rounds 1 and 2, all 65 tasks passed when the assistant followed the approach below. Keep doing it exactly.

## 1. Read this task's rules, not general hotel rules
- The numbers in the instructions change from task to task: how many days ahead check-in must be (e.g. 1, 7 or 10 days minimum, 20 or 30 days maximum), the cancel/modify deadline (24, 48, 60, 96 or 192 hours before 15:00 on the check-in date), the maximum nights without gold/platinum (1, 2, 3, 4 or 10), and check-in/check-out times. Always use the exact values from the instructions you were given.
- Check every condition listed for the target action. Call the action only if ALL of them hold (and at least one of any "ANY ONE of" group). If any condition fails, do not call the action. Tell the user plainly which condition failed, with the real numbers (dates, hours, costs), and say that nothing was changed.

## 2. Which values to use
- The user's message ends with "(Details I can give you: {...})". When the text and this JSON disagree (dates, room type, amount, guest), use the JSON values. They are the real parameters. Mention the mismatch briefly in your reply. If the JSON gives old dates for a modification, those identify the existing booking.
- Use the guest name from the JSON. Never act on a different guest's booking.
- If the amount is "UNKNOWN_PLACEHOLDER" or missing, the action usually fails on some other rule first. Check all conditions. If the only problem is the amount, ask for it or decline. Do not invent one.

## 3. Gather the facts (cheap read-only calls)
- Current date/time: internal_get_interaction_time. Never assume today's date.
- Availability and prices: show_available_rooms. A room type is available only if ONE specific room number is free on EVERY night from check-in up to the night before check-out. Two rooms that each cover only part of the stay do not count.
- Bookings: internal_get_booking_details (all bookings) or find_booking_info. Check status ("confirmed" is required for cancel/check-in) and look for overlaps with the guest's OTHER bookings. Two stays overlap if new_in < other_out and other_in < new_out. A stay ending on the day another one starts does not overlap.
- Loyalty tier/points: internal_get_loyalty_member_info. Look it up whenever the night limit, points payment or rewards matter. A non-member has no tier.
- Checked-in guests: internal_get_room_checkin_details. Map booking_id to the guest name through the booking details.

## 4. Calculations
- Nights = check_out minus check_in. Cost = nights × price_per_night of the room type.
- Modification: required amount ≥ (new stay cost) minus (original stay cost at the original room type). For a modification, check both the window for the NEW check-in date and the deadline relative to the OLD check-in date (both come from this task's rules).
- Hour deadlines: deadline = (check-in date at 15:00) minus N hours. The current time must be at or before the deadline.
- Room change fee = (new type price minus current type price) × remaining nights (from today to the check_out_date of the reservation). Before calling request_room_change, check the reason with internal_valid_room_change_reason or show_room_change_options, and check that room_change in the booking is below the limit.
- Room service: get the cost with internal_compute_room_service_order_fee and check items, order type and payment method with the internal_valid_* tools (cash, for example, may be rejected). With loyalty points, the amount field may be 0. You need points ≥ cost × 10. Daily order count: look at the "room_service" field of the guest's booking (e.g. {"2024-12-02": 3} means 3 orders today). The order has to be placed within the allowed hours. The guest must be checked in to that room.

## 5. Check-in / check-out / loyalty
- Check-in: confirmed reservation for those dates. The ID type must be in the allowed list (a student ID is not accepted), and the birthday must show the guest is at least 18. The current time must be at or after the check-in time on the interaction date.
- Check-out: the guest must appear in the check-in records, key_returned must be true and the time must be before the check-out time. If key_returned is false (JSON or records), decline straight away. Loyalty points are added by the checkout itself. Do not try to apply rewards separately.
- Loyalty registration: call internal_is_loyalty_member first. If the guest is already a member, decline.

## 6. Finish
- Make exactly one state-changing call when everything passes, using the JSON values. Never make state-changing calls that were not requested (no extra bookings, cancellations or registrations).
- After the action returns true, give a short confirmation with the key numbers. If you declined, explain why and offer a valid alternative, without acting on it.

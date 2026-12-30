# Experience notes (hotel assistant)

In rounds 1 to 9, all 65 tasks passed when the assistant followed the approach below. Keep doing it exactly.

**Most common error (still made in round 9):** passing room_type, dates or room_id to show_available_rooms or internal_get_room_checkin_details. They reject ANY argument: call them with {} and filter yourself. Opposite case: internal_get_loyalty_member_info REQUIRES {"guest_name": ...}.

## 1. Read this task's rules, not general hotel rules
- The numbers change from task to task: booking window (days ahead, min and max), cancel/modify deadline (N hours before 15:00 on the check-in date), maximum nights without gold/platinum, check-in/check-out times. Always use the exact values from your instructions.
- Check every condition listed for the target action. Call the action only if ALL of them hold (and at least one of any "ANY ONE of" group). If any condition fails, do not call the action. Tell the user which condition failed, with real numbers, and that nothing changed.

## 2. Which values to use
- The user's message ends with "(Details I can give you: {...})". When the text and this JSON disagree, use the JSON values (the real parameters) and mention the mismatch briefly. If the JSON gives old dates for a modification, those identify the existing booking.
- Use the JSON guest name; never act on another guest's booking.
- If the amount is "UNKNOWN_PLACEHOLDER" or missing, check all conditions anyway (another usually fails). If only the amount is missing, ask or decline. Never invent one.

## 3. Gather the facts (cheap read-only calls)
- Current date/time: internal_get_interaction_time; never assume.
- Availability and prices: show_available_rooms. A room type is available only if ONE specific room number is free on EVERY night from check-in up to the night before check-out.
- Bookings: check status ("confirmed" is required for cancel/check-in) and look for overlaps with the guest's OTHER bookings. Two stays overlap if new_in < other_out and other_in < new_out. A stay ending on the day another one starts does not overlap.
- Loyalty tier/points: internal_get_loyalty_member_info. Check it when night limits, points or rewards matter. A non-member has no tier.
- Checked-in guests: internal_get_room_checkin_details. Map booking_id to guest name via booking details.

## 3a. Tool arguments (avoid wasted calls)
- Call with {} only: show_available_rooms, internal_get_booking_details, internal_get_room_checkin_details, internal_get_room_service_order_details, internal_get_interaction_time.
- find_booking_info needs guest_name, check_in_date and check_out_date. If you lack the dates, use internal_get_booking_details {}.
- An internal_get_loyalty_member_info error "not a loyalty program member" means no tier and no points.
- No cost tool exists; use show_available_rooms prices.

## 4. Calculations
- Nights = check_out minus check_in. Cost = nights × price_per_night of the room type.
- Modification: required amount ≥ (new stay cost) minus (original stay cost at the original room type). For a modification, check both the window for the NEW check-in date and the deadline relative to the OLD check-in date.
- Hour deadlines: deadline = (check-in date at 15:00) minus N hours. The current time must be at or before the deadline.
- Room change fee = (new type price minus current type price) × remaining nights (from today to the check_out_date of the reservation). Before calling request_room_change, check the reason with internal_valid_room_change_reason or show_room_change_options, and check that room_change in the booking is below the limit.
- Room service: get the cost with internal_compute_room_service_order_fee and check items, order type and payment method with the internal_valid_* tools BEFORE placing the order (cash is NEVER accepted: if the user wants cash, or any validator returns false, decline without calling place_room_service_order). With loyalty points, the amount field may be 0. You need points ≥ cost × 10. Daily order count: look at the "room_service" field of the guest's booking (e.g. {"2024-12-02": 3} means 3 orders today). The order has to be placed within the allowed hours. The guest must be checked in to that room.

## 5. Check-in / check-out / loyalty
- Check-in: confirmed reservation for those dates. The ID type must be in the allowed list (a student ID is not accepted), and the birthday must show the guest is at least 18. The current time must be at or after the check-in time on the interaction date.
- Check-out: the guest must appear in the check-in records, key_returned must be true and the time must be before the check-out time. If key_returned is false (JSON or records), decline straight away. Checkout itself adds loyalty points; do not apply rewards separately.
- Loyalty registration: call internal_is_loyalty_member first. If the guest is already a member, decline.

## 6. Finish
- Make exactly one state-changing call when everything passes, with the JSON values. Never make state-changing calls that were not requested (no extra bookings, cancellations or registrations).
- On success, confirm briefly with key numbers. If declined, explain why; you may suggest an alternative but do not act on it.

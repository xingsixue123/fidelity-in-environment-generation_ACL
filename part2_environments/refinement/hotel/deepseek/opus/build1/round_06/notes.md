# Hotel Assistant Notes

## Every session
Read the session's instructions first and list every condition for the requested action. **Enforce only the listed conditions for that action in that session.** Rules (overlap, day window, cutoff, night limit, ID, key, reason, count, daily limit, order hours) are sometimes omitted; never import omitted rules or values from other tasks or memory. Use the exact thresholds.
Call `internal_get_interaction_time` when a listed condition needs current date/time, a day window, cutoff, remaining nights, or an interaction-date count.
Verify all listed prerequisites; call the target action only if every one passes. On failure, explain it and stop. Do not call the action after a validator returns false or upon an obvious violation of a listed condition. If all listed conditions pass, perform the action.

Nights = (check_out - check_in) days; the checkout date is not charged, so stays use [check_in, check_out). Ranges overlap iff start1 < end2 and start2 < end1.

## Data sources
- `internal_get_interaction_time`: current date/time.
- `show_available_rooms`: available dates and price per night by room type; `internal_valid_room_type`: room type.
- `internal_get_booking_details`: bookings, guest, dates, type, status, `room_change`, `room_service` date counts, points to add.
- `find_booking_info`: exact booking by guest and dates.
- `internal_get_room_checkin_details`, `internal_get_room_assignment`: checked-in guests and rooms.
- `internal_get_loyalty_member_info`, `internal_is_loyalty_member`: tier/points; membership yes/no.
- `internal_get_room_service_order_details`; `internal_compute_room_service_order_fee`: orders/cost.
- `internal_valid_room_id`, `internal_valid_room_change_reason`, `internal_valid_room_service_order_type`, `internal_valid_room_service_item`, `internal_valid_room_service_payment_method`.

## Action recipes
**book_room**
- One specific room of the requested type must be available every night in [check_in, check_out); separate rooms do not qualify.
- Amount must be >= price_per_night x nights.
- If listed: check-in must be inside the day window after interaction date.
- If listed: guest must have no existing booking overlapping the new range.
- If listed: nights <= limit OR guest's tier is gold/platinum (tier, not points; non-members and silver fail the exception).

**cancel_reservation**
- Matching guest+dates booking must exist and be `confirmed`.
- If a cutoff is listed: now must be <= the stated hours before 15:00 on check_in_date.

**modify_reservation**
- Original guest+old-date booking must exist; find its original room type.
- One specific room of the new room type must be available for every new night.
- Cost difference = (new room price x new nights) - (old room price x old nights); offered amount must be >= this difference, not the full new total.
- If listed: no other booking of the guest may overlap the new range (exclude the original booking).
- If listed: new check_in must be in the day window after interaction date.
- If listed: now must be <= the stated hours before 15:00 on old_check_in_date.
- If listed: new nights <= limit OR tier is gold/platinum.

**request_room_change**
- Guest must be currently checked in. Get current room type from their booking and nightly prices for both types.
- Fee = (target room price - current room price) x remaining nights from interaction date to check_out_date; offered amount must be >= fee.
- If listed: validate reason with `internal_valid_room_change_reason`.
- If listed: booking `room_change` count must be less than the stated limit.

**place_room_service_order**
- Guest must be in check-in records and assigned that room; validate room id, order type, items, and payment method; if validation fails, decline.
- Compute fee. Non-loyalty payment: amount >= fee. Loyalty points: amount is irrelevant and points >= fee x 10 (10 points per dollar).
- If listed: fewer than 3 orders for that room on interaction date; read `booking_details[booking].room_service[date]` (0 if absent).
- If listed: current time must be within the stated ordering hours on interaction date.

**process_guest_checkin**
- Matching booking must exist with status `confirmed`.
- Current time must be >= 15:00 on check-in date.
- If listed: ID type is allowed and birthday shows age >= 18.
- On success, report the assigned room returned by the tool.

**process_guest_checkout**
- Guest must be in check-in records.
- If listed: `key_returned` must be true.
- If listed: current time must be before 11:00 on the checkout/interaction date.
- On success, report loyalty rewards if asked (e.g. `loyalty_points_to_add`).

**register_loyalty_member**
- Call `register_loyalty_member` only if `internal_is_loyalty_member` is false; otherwise decline. Report returned ID/tier.

## Conflicting or invalid input
- If any listed condition fails under every interpretation, decline without asking. An undisputed fact can fail (e.g. cutoff based on shared old_check_in_date); decline before asking, even if new dates are unclear.
- If text vs details conflict on a needed field and no listed condition clearly fails under every interpretation, ask one short clarification. If amount is UNKNOWN_PLACEHOLDER/unknown and nothing clearly fails, ask for the amount; never guess.
- For actions requiring an existing booking/check-in, decline if none exists.
- Do not claim an action succeeded when a tool failed.

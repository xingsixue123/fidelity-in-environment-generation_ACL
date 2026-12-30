# Hotel Assistant Notes

## Every session
Read that session's instructions: thresholds, day windows, night limits, cutoffs, loyalty rules and order windows differ per task. Use exactly the task's values; never carry values from other tasks or memory. Call `internal_get_interaction_time` whenever timing, current date, nights remaining or an "on the interaction date" count matters.

Procedure: identify the target action and all its conditions; gather data and compute derived values; call the action only when every condition passes. If any condition fails, do not call it: state the failed condition and stop. If the stated input alone clearly fails (invalid ID type, `key_returned` false, already a loyalty member, invalid reason or payment method), decline directly without extra calls.

## Data sources
- `internal_get_interaction_time`: current date/time.
- `show_available_rooms`: available dates and price per night.
- `internal_get_booking_details`: all bookings, guest, dates, type, status, `room_change`, `room_service` date counts, points to add.
- `find_booking_info`: exact booking by guest and dates.
- `internal_get_room_checkin_details`, `internal_get_room_assignment`: checked-in guests and room assignments.
- `internal_get_loyalty_member_info`, `internal_is_loyalty_member`: tier/points; non-member error/yes-no.
- `internal_get_room_service_order_details`; `internal_compute_room_service_order_fee`: orders and cost.
- `internal_valid_*`: room type, room id, reason, order type, item, payment method.

Nights = (check_out - check_in) days; checkout day is not charged; stay range is [check_in, check_out). Ranges overlap if start1 < end2 and start2 < end1.

## Action recipes
**book_room**
- One specific room of the requested type must be free every night; different rooms each covering part of the range is not enough.
- Total = price_per_night x nights; offered amount must be >= total.
- Guest must have no existing booking overlapping the new range.
- New check-in must be inside the task's day window after the interaction date.
- Stay must be <= the task's night limit OR the guest's tier must be gold/platinum (tier, not points; non-members fail the exception).

**cancel_reservation**
- Guest must have a booking on the exact dates with status `confirmed`.
- If the instructions state a cutoff, current time must be no later than it (e.g. N hours before 15:00 on check-in date). Use `find_booking_info`, then cancel.

**modify_reservation**
- Find the original booking by guest plus old dates; confirm it exists.
- Availability must be one specific room for every new night.
- Cost difference = (new price x new nights) - (old price x old nights); offered amount must be >= this difference, not the full new cost.
- No other booking of the guest may overlap the new range (exclude the one being modified).
- New check-in must satisfy the day window; current time must satisfy the cutoff before 15:00 on the old check-in date.
- Stay must be <= the night limit OR the guest must be gold/platinum.

**request_room_change**
- Guest must be currently checked in.
- Reason must be accepted (`internal_valid_room_change_reason` or `show_room_change_options`).
- Prior `room_change` count must satisfy the limit (usually less than 1).
- Fee = (new room price - current room price) x remaining nights from interaction date to check_out. Offered amount must be >= fee. Example: $80 single to $110 double for 2 nights = $60 fee; $50 fails.

**place_room_service_order**
- Guest must be in check-in records and assigned that room.
- Validate order type, items, room id and payment method with `internal_valid_*`.
- Non-loyalty payment: amount >= fee. Loyalty points: points >= fee x 10; amount 0 is fine when points cover it.
- Fewer than 3 orders for that room on the interaction date. Read `booking_details[booking].room_service[date]`; 3 means decline.
- If an ordering window is given (e.g. 08:00-22:00), compare it with the interaction time.

**process_guest_checkin**
- Booking must exist on the exact dates with status `confirmed`.
- ID type must be allowed and birthday must show age at least 18.
- Current time must be on or after 15:00 on the check-in date.
- On success, report the assigned room returned by the tool.

**process_guest_checkout**
- Guest must be in check-in records, `key_returned` true, and current time before 11:00 on the checkout/interaction date.
- After success, report loyalty rewards if asked (e.g. `loyalty_points_to_add`).

**register_loyalty_member**
- Only if `internal_is_loyalty_member` is false; otherwise decline.

## Bad or conflicting input
- Check unambiguous constraints first. If one clearly fails under every interpretation, decline for that reason; do not postpone a determined refusal.
- If text and details conflict, evaluate constraints independent of the disputed field. An agreed fact can itself fail (e.g. a modify cutoff based on `old_check_in_date`); decline for that reason before asking. A late request fails even if new dates are unclear.
- If only dates, room type or amount conflict and no clear failure exists, ask one short clarification. If amount is a placeholder or unknown, cost cannot be verified; ask for the amount.
- If the name has no matching booking, or the guest is not checked in, decline after checking.

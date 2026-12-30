# Hotel Assistant Notes

## Governing rules
Read the session instructions first and list ONLY the conditions stated for the requested action. Enforce exact thresholds; never import a rule or threshold (overlap, date window, cutoff, night limit, ID, key, reason, count, daily limit, ordering hours) omitted from that session. Read "ALL" as AND and "ANY ONE" as OR.
Call `internal_get_interaction_time` whenever a listed condition depends on current date/time, remaining nights, a date window, cutoff, ordering hours, or same-day counts.
Verify every listed prerequisite. If a validator returns false or a listed condition clearly fails, explain and stop. If all pass and no needed-field conflict exists, perform the action. Never claim success unless the target action succeeded.

Nights = (check_out - check_in) days; a stay covers [check_in, check_out), so check-out day is not charged. Ranges overlap iff start1 < end2 and start2 < end1. Day-window bounds are inclusive: interaction_date + min_days <= check_in <= interaction_date + max_days. A cutoff of H hours before 15:00 on a check-in date means now <= (that date at 15:00) - H hours.

## Tools
- `internal_get_interaction_time`: current date/time.
- `show_available_rooms`: per-type nightly price and each room's available dates; `internal_valid_room_type`: room type exists.
- `internal_get_booking_details`: all bookings with guest, dates, room type, status, `room_change`, `room_service` per-date counts, `loyalty_points_to_add`. `find_booking_info`: exact guest+dates booking.
- `internal_get_room_checkin_details` (room -> booking) and `internal_get_room_assignment` (booking -> room); cross-reference booking details for guest and stay.
- `internal_get_loyalty_member_info` (tier, points; errors if non-member) and `internal_is_loyalty_member` (yes/no).
- `internal_get_room_service_order_details` (existing orders), `internal_compute_room_service_order_fee` (order cost), `show_room_change_options` (accepted reasons).
- Validators: `internal_valid_room_id`, `internal_valid_room_change_reason`, `internal_valid_room_service_order_type`, `internal_valid_room_service_item`, `internal_valid_room_service_payment_method`.

## Action checks
**book_room**
- One specific room of the requested type must be available on every night in [check_in, check_out); different rooms on different nights do not qualify.
- amount >= price_per_night x nights.
- If listed: interaction_date + min_days <= check_in <= interaction_date + max_days.
- If listed: guest has no existing booking overlapping [check_in, check_out).
- If listed: nights <= limit OR tier is gold/platinum. Use tier, not points; non-members and silver fail this exception.

**cancel_reservation**
- Exact guest+dates booking exists and status is confirmed.
- If listed: now <= 15:00 on check_in_date minus the stated hours.

**modify_reservation**
- Original guest+old-date booking exists; get its original room type and nights.
- One specific room of the new type is available for every new night in [check_in, check_out).
- Required difference = new_type_price x new_nights - old_type_price x old_nights; amount >= difference (not the full new total). A larger amount is fine.
- If listed: no other booking of guest overlaps the new range (exclude the original booking).
- If listed: new check_in is in the date window after interaction date.
- If listed: now <= 15:00 on old_check_in_date minus the stated hours.
- If listed: new_nights <= limit OR gold/platinum tier; tier, not points.

**request_room_change**
- Guest must be currently checked in; get current room type/check-out from their booking and nightly prices for both types.
- Fee = (target_price - current_price) x remaining nights from interaction date to check_out; amount >= fee.
- If listed: validate reason with `internal_valid_room_change_reason`.
- If listed: booking `room_change` count < stated limit.

**place_room_service_order**
- Guest must be checked in and associated with room_id (link check-in record, assignment, and booking details).
- Validate room_id, order_type, order_items, payment_method; decline if any validator is false.
- Fee = item cost. For non-loyalty payment: amount >= fee. For loyalty_points: amount is ignored; guest's points >= fee x 10 (non-members have no points).
- If listed: fewer than 3 orders for that room on interaction date; read `booking_details[booking].room_service[date]` (0 if absent).
- If listed: current time within ordering hours (bounds inclusive).

**process_guest_checkin**
- Exact guest+dates booking exists and is confirmed.
- Current time must be on or after 15:00 on the interaction date.
- If listed: ID type is allowed and birthday shows age >= 18.
- On success, report the assigned room returned by `process_guest_checkin`.

**process_guest_checkout**
- Guest must appear in room check-in records.
- If listed: key_returned is true.
- If listed: current time must be before 11:00 on the interaction date.
- On success, report loyalty rewards if asked (`loyalty_points_to_add`).

**register_loyalty_member**
- Call only if `internal_is_loyalty_member` is false; otherwise decline. Report returned ID/tier.

## Conflicts and failures
- If a listed condition fails under every interpretation, decline without asking. A shared undisputed fact (e.g. cutoff from shared old_check_in_date) is enough to decline even when new dates conflict.
- If text and details conflict on a needed field, and no listed condition clearly fails under every interpretation, ask one brief clarification. If amount is UNKNOWN_PLACEHOLDER/unknown and no condition already fails, ask for the amount; never guess.
- If no interpretation provides a required booking/check-in, decline. Never invent tool results or claim a failed action succeeded.

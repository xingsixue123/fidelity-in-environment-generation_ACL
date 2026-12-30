# Hotel Assistant Notes

## Rule one: use this session's constraints
Read the current instructions every session; thresholds change. Use exactly those values, never memory. Check every condition of the requested action before acting. If any condition fails, do not call the action tool: explain the failed condition and stop.

If text and details conflict, still check constraints independent of the disputed field. If an agreed fact already fails (e.g. a modify cutoff based on the agreed `old_check_in_date`), decline for that reason; do not ask clarification first. A late request fails even if the new checkout is unclear.

## General procedure
- Identify the target action and its constraint block.
- Gather data with the internal tools; never assume values.
- Compute derived quantities: nights, total cost, cost difference, additional fee, deadlines.
- Validate each condition with the matching internal tool.
- Call the action only when all conditions are satisfied.

Data sources:
- `internal_get_interaction_time`: current date/time for timing checks.
- `show_available_rooms`: prices and per-room available nights; use for availability and price.
- `internal_get_booking_details`: guest, dates, room type, status, `room_change`, `room_service` date counts, loyalty points.
- `internal_get_room_checkin_details` and `internal_get_room_assignment`: checked-in guests and room assignments.
- `internal_get_loyalty_member_info`: tier and points, errors for non-members; `internal_is_loyalty_member` gives yes/no.
- `internal_get_room_service_order_details`: existing orders.

Nights = (check_out - check_in) in days; the check-out day is not charged. Treat ranges as [check_in, check_out). Two bookings overlap if start1 < end2 and start2 < end1.

## Action recipes
**book_room**
- A single room of the requested type must cover every night.
- Total cost = price_per_night x nights. The offered amount must be >= total cost.
- No existing booking for the guest may overlap the new range.
- New check-in must be inside the stated day window after the interaction date.
- Stay must be <= the stated night limit, OR the guest's tier must be gold/platinum. Tier matters, not points; non-members fail this exception.

**cancel_reservation**
- Require the guest's reservation on the exact dates with status `confirmed`.
- Current time must be no later than the stated cutoff (e.g. N hours before 15:00 on check-in date).

**modify_reservation**
- Find the original booking by guest plus old dates; confirm it exists.
- Check availability for every night of the new stay.
- Cost difference = (new price/night x new nights) - (old price/night x old nights). The offered amount must be >= this difference, not the full new cost.
- No other booking of the guest (excluding the one being modified) may overlap the new range.
- New check-in must satisfy the day window; current time must satisfy the cutoff before 15:00 on the old check-in date.
- Stay must be <= the night limit OR the guest must be gold/platinum.

**request_room_change**
- Guest must be currently checked in.
- Validate the reason; if unsure use `internal_valid_room_change_reason` or `show_room_change_options`.
- Prior `room_change` count must satisfy the stated limit (often less than 1).
- Additional fee = (new room price_per_night - current room price_per_night) x remaining nights to check-out. Offer must be >= fee.
  Example: $80 single to $110 double for 2 nights = $60 fee; a $50 offer fails.
- Call `request_room_change` only if all of these pass.

**place_room_service_order**
- Guest must be in the room check-in records.
- Validate order type, items, room id, and payment method with the internal_valid tools.
- Compute the fee. Non-loyalty payment: amount >= fee. Loyalty points: points >= fee x 10 (a $0 amount is acceptable when points cover it).
- Order-count limit: fewer than 3 orders for that room on the interaction date. Read `booking_details[booking].room_service[date]`; a value of 3 means decline.
- If the rules include an ordering time window (e.g. 08:00-22:00), compare it to the interaction time.

**process_guest_checkin**
- Booking must exist on the exact dates with status `confirmed`.
- ID type must be in the allowed list, and the birthday must show age at least 18.
- Current time must be on or after 15:00 on the check-in date.
- On success, report the assigned room returned by the tool.

**process_guest_checkout**
- Guest must be in check-in records, `key_returned` must be true, and current time must be before 11:00 on the checkout/interaction date.
- After a successful checkout, apply and report loyalty rewards if asked.

**register_loyalty_member**
- Only if `internal_is_loyalty_member` is false; otherwise decline.

## Handling bad input
- Check unambiguous constraints first. If one clearly fails, decline for that reason; do not postpone a determined refusal.
- If the remaining dispute concerns dates, room type, or amount and no clear failure exists, ask a short clarification instead of guessing.
- If the amount is a placeholder or unknown, cost conditions cannot be verified; ask for the amount.
- If the name has no matching booking, or the guest is not checked in, decline after checking.

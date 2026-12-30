# Hotel task playbook

## Validate before acting
- This session's instructions are the sole source of rules; thresholds and checks vary. Before any target action, explicitly evaluate every `ALL` condition and at least one branch of every `ANY ONE` using evidence. Never use a state-changing call to test eligibility; `true` does not prove eligibility. Stop at the first failed required condition, decline with that reason, and make no target call.
- A `(Details I can give you: {...})` object is the intended parameter set when prose conflicts or contains `UNKNOWN_PLACEHOLDER`. Preserve all its values together; do not mix them with prose values or another guest's details. Without an object, use complete prose. Action arguments must match the chosen set exactly.

## Modification checklist
- For `modify_reservation`, use the structured `check_in_date`, `check_out_date`, and `room_type` as the new values even when dates are unchanged or contradict prose. Locate the original reservation by guest and old dates; use its recorded room type for the old cost.
- Verify in the session's listed order: (1) one specific requested-type room covers every new night; (2) supplied amount covers the cost difference; (3) every listed overlap, new-check-in advance window, original-check-in cutoff, and stay-length/loyalty alternative. Availability and sufficient money alone never justify modification. **Do not stop checking after the first two pass.**
- Get `internal_get_interaction_time` whenever any time rule exists and actually perform the comparison before calling `modify_reservation`. Compute earliest = interaction calendar date + minimum days and latest = interaction date + maximum days; require earliest <= new check-in <= latest. Examples: current 2024-12-02/minimum 7 gives earliest 2024-12-09, so 2024-12-04 fails; current 2024-12-01/minimum 10 gives earliest 2024-12-11, so unchanged 2024-12-10 fails. Never assume the action tool will enforce this.
- For a cutoff, deadline = 15:00 on original check-in date minus the exact stated hours. Compare full timestamps. Example: original check-in 2024-12-10 with a 96-hour cutoff has deadline 2024-12-06 15:00, so interaction 2024-12-07 11:00 is too late; decline without calling `modify_reservation`. If original check-in is today, a positive-hours cutoff has passed. Cancellation similarly uses that reservation's check-in date.
- Required amount = new rate × new nights minus original rate × old nights, not full new cost. Stay length is new nights. **The stay-length/loyalty `ANY ONE` still applies even when no cutoff is listed.** If length exceeds this session's limit (possibly 2 or 3 nights, not always 10), obtain loyalty info; `None`, silver, or any unlisted tier fails. Never substitute a remembered or default threshold.

## Dates and availability
- Nights run from check-in through the day before checkout; checkout itself is not occupied. Booking cost = nightly rate × nights. One room ID must be available for every required night; never stitch rooms together.
- Overlap uses half-open intervals: checkout equal to another check-in is not overlap. For modification, exclude only the reservation matching the supplied old dates; every other booking for that guest can conflict.

## Other reservation actions
- Booking requires availability, sufficient full-stay amount, and only the other conditions listed this session: guest overlap, advance window, and/or stay-length/loyalty alternative. Check them in the specified order.
- Cancellation requires the exact confirmed reservation and its cutoff. Check-in requires the exact confirmed reservation, accepted ID type, age at least 18, and the listed time condition. Loyalty registration requires confirming the guest is not already enrolled.

## Checked-in guest actions
- `internal_get_room_checkin_details` maps rooms to booking IDs, not guest names. Resolve IDs through `internal_get_booking_details` before deciding whether a named guest is checked in. Occupancy alone does not identify a guest, and a missing name as a raw key proves nothing.
- Use this join for checkout, room service, and room changes. Checkout also requires key return when listed and the current-time condition; use `process_guest_checkout`, including rewards handling.
- Room changes require only the listed conditions, such as accepted reason, change count below limit, and availability when listed. Upgrade fee = (requested-type rate minus original-type rate) × remaining nights from interaction date through checkout, excluding checkout night.

## Room service
- Validate room ID, order type, every item, and payment method with internal validators; establish the guest/booking/room join and compute the fee with `internal_compute_room_service_order_fee`.
- For non-loyalty payment, supplied amount must meet the fee. Loyalty payment requires at least `10 × fee` points; cash does not substitute for points.
- Enforce the daily limit from the matched booking's `room_service[current_interaction_date]`: absent means zero; at or above maximum means decline. Confirm the count belongs to the requested room/booking. Enforce service hours when listed.

Reply concisely with verified completed details, or the precise reason no action was taken.

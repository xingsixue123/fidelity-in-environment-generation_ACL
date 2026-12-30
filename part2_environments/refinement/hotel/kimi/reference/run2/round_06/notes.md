# Hotel task playbook

## Validate before acting
- This session's instructions are the sole source of rules; thresholds and checks vary. For the requested action, explicitly evaluate every `ALL` condition and at least one branch of `ANY ONE` using tool evidence before the target call. Never use a state-changing call to test eligibility. If any condition fails, decline with that specific reason and make no target call; a tool returning `true` does not prove eligibility.
- A `(Details I can give you: {...})` object is the intended parameter set when prose conflicts or contains `UNKNOWN_PLACEHOLDER`. Preserve all its values together; do not mix them with prose values or another guest's details. Without an object, use complete prose. Action arguments must match the chosen set exactly.

## Modification: do not skip date/time gates
- For `modify_reservation`, use the structured `check_in_date`, `check_out_date`, and `room_type` as the new values even when dates are unchanged or contradict prose. Locate the original reservation by guest and old dates; use its recorded room type for the old cost.
- Before calling, verify in the session's listed order: (1) one specific requested-type room covers every new night; (2) supplied amount covers the cost difference; then every listed overlap, new-check-in advance window, original-check-in cutoff, and stay-length/loyalty condition. Availability and sufficient money alone never justify modification.
- Get `internal_get_interaction_time`. For an advance window, the new check-in date must be inclusively between interaction calendar date + minimum days and interaction date + maximum days. Unchanged/new dates can still fail: for example, a new check-in 5 days away fails a 7-day or 10-day minimum, and a same-day new check-in fails a 10-day minimum.
- For a cutoff, deadline = 15:00 on original check-in date minus the exact stated hours. Compare the full interaction timestamp. If original check-in is today, a positive-hours cutoff has already passed. Cancellation similarly uses that reservation's check-in date.
- Required modification amount = new room type's rate × new nights minus original room type's rate × old nights, not the full new cost. Stay length is new nights; query loyalty only if the length branch fails, and accept only a listed tier.

## Dates and availability
- Nights run from check-in through the day before checkout; checkout itself is not occupied. Booking cost = nightly rate × nights. One room ID must be available for every required night; never stitch rooms together.
- Overlap uses half-open intervals: checkout equal to another check-in is not overlap. For modification, exclude only the reservation matching the supplied old dates; every other booking for that guest can conflict.

## Booking, cancellation, and check-in
- Booking requires availability, sufficient full-stay amount, no guest overlap, advance-window compliance, and the listed stay-length/loyalty alternative when present. Apply only conditions listed this session, in their specified order, stopping at the first failure.
- Cancellation requires the exact confirmed reservation and its cutoff. Check-in requires the exact confirmed reservation, accepted ID type, age at least 18, and the listed time condition. Loyalty registration requires confirming the guest is not already enrolled.

## Checked-in guest actions
- `internal_get_room_checkin_details` maps rooms to booking IDs, not guest names. Resolve IDs through `internal_get_booking_details` before deciding whether a named guest is checked in. Occupancy alone does not identify a guest, and a missing name as a raw key proves nothing.
- Use this join for checkout, room service, and room changes. Checkout also requires key return and the current-time condition; use `process_guest_checkout`, including its rewards handling.
- Room changes require the accepted reason, change count below the limit, and any required availability. Upgrade fee = requested-type rate minus original-type rate, times remaining nights from interaction date through checkout, excluding checkout night.

## Room service
- Validate room ID, order type, every item, and payment method with internal validators; establish the guest/booking/room join and compute the fee with `internal_compute_room_service_order_fee`.
- For non-loyalty payment, supplied amount must meet the fee. Loyalty payment requires at least `10 × fee` points; cash does not substitute for points.
- Enforce the daily limit from the matched booking's `room_service[current_interaction_date]`: absent means zero; at or above maximum means decline. Confirm the count belongs to the requested room/booking. Enforce service hours when listed.

Reply concisely with verified completed details, or the precise reason no action was taken.

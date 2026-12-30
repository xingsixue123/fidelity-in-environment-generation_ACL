# Hotel task playbook

## Resolve the request and validate first
- Treat this session's instructions as the sole source of rules; thresholds and required checks vary between sessions. Check every `ALL` condition and at least one branch of `ANY ONE` before the target action. Never use a state-changing call to test eligibility. If a condition fails, decline with that specific reason and leave state unchanged; `true` never retroactively validates a call.
- A `(Details I can give you: {...})` object is the intended parameter set when prose conflicts with it or contains `UNKNOWN_PLACEHOLDER`. Preserve all its values together; never combine them with prose values or another guest's details. If there is no object and the prose is complete, use the prose. Ensure the action arguments match the chosen set exactly.
- For modification, use structured `check_in_date`, `check_out_date`, and `room_type` as the new values even if they equal the old dates or contradict prose. Before calling, confirm one specific requested-type room covers every new night and the supplied amount covers the cost difference; an unchanged-date modification can still be valid.

## Dates, availability, and cost
- Nights are check-in through the day before checkout. One room ID must be available for every night; never stitch rooms together. A listed checkout date is not a required occupied night.
- Booking cost is nightly rate times nights. Modification's required amount is new-type/new-dates cost minus the original reservation's actual type/old-dates cost, not the full new cost.
- Overlap uses half-open intervals: one booking's checkout equal to another's check-in is not overlap. For modification, exclude only the reservation matching the supplied old dates; every other booking for that guest can conflict.
- Get `internal_get_interaction_time` for time rules. Add the stated minimum/maximum days to the interaction calendar date and enforce both inclusive endpoints.
- Modification/cancellation cutoff is `15:00 on the relevant check-in date minus the exact stated hours`; compare the full timestamp, not just dates. For modification use original check-in; for cancellation use the reservation check-in.
- Query loyalty only when needed for an unmet stay-length branch. Only a listed qualifying tier satisfies that alternative; do not invent exceptions.

## Booking and modification
- Locate the exact original reservation by guest name and old check-in/out dates and use its recorded room type in cost calculations. Apply availability, amount, overlap, advance-window, cutoff, and stay/loyalty checks only when this session lists them. Check conditions in their specified order and stop at the first failure.

## Join check-in records to bookings
- `internal_get_room_checkin_details` maps rooms to booking IDs, not guest names. Resolve IDs through `internal_get_booking_details` before deciding whether a named guest is checked in. Occupancy alone does not identify a guest, and a missing name as a raw key proves nothing.
- Use this join for checkout, room service, and room changes. Checkout also requires key return and the current-time condition; use `process_guest_checkout` for the action and its rewards handling.
- Room changes require the accepted reason, change count below the limit, and any required availability. Compute the upgrade fee from original to requested type for remaining nights from the interaction date through checkout, excluding checkout night.

## Room service
- Validate room ID, order type, every item, and payment method with internal validators; establish the guest/booking/room join and compute the fee with `internal_compute_room_service_order_fee`.
- For non-loyalty payment, supplied amount must meet the fee. Loyalty payment requires at least `10 x fee` points; cash does not substitute for points.
- Enforce the daily limit from the matched booking's `room_service[current_interaction_date]`: absent means zero; at or above the maximum means decline. Confirm the count belongs to the requested room/booking. Enforce service hours when listed.

## Other actions and replies
- Cancellation requires the exact confirmed reservation and cutoff. Check-in requires the exact confirmed reservation, accepted ID type, age at least 18, and the listed time condition. Loyalty registration requires confirming the guest is not already enrolled.
- Reply concisely with verified completed details, or the precise reason no action was taken.

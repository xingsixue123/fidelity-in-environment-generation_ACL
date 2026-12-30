# Hotel task playbook

## Mandatory validation gate
- Treat the current session's instructions as the sole source of rules. Thresholds, windows, stay limits, and required checks vary; do not import rules from another session. Make a checklist for the target action. Every `ALL` condition must pass; one branch of `ANY ONE` is sufficient.
- Use the structured `(Details I can give you: {...})` values as the intended parameters when prose conflicts with them or contains `UNKNOWN_PLACEHOLDER`. Keep that coherent parameter set throughout; never mix in another guest's details.
- Before **every state-changing call**, explicitly compare each condition with actual tool results. Never call the target action to test eligibility. As soon as a required condition fails, stop, explain that precise failure, and leave state unchanged. A target-tool result of `true` does not retroactively justify the call.

## Dates, availability, and money
- Nights run from check-in through the day before checkout. One specific room ID of the requested type must be available on every night; do not stitch together different rooms. Checkout-date availability alone is irrelevant.
- Booking cost = nightly rate x nights. Modification's required amount is the **cost difference**: new room type/new dates cost minus the original reservation's actual room type/old dates cost, not necessarily the full new cost.
- Overlap uses half-open intervals: checkout on another booking's check-in date is not overlap. For modification, exclude only the reservation matching the supplied old dates; all other bookings for that guest can conflict.
- Obtain `internal_get_interaction_time` whenever a time rule applies. For an advance-day window, add the stated days to the interaction **calendar date** and enforce both inclusive endpoints. Thus, with a 7-day minimum, a December 2 interaction cannot book December 5.
- For modification/cancellation cutoffs, calculate `15:00 on the relevant original/check-in date minus the exact stated hours`, then compare the **full interaction timestamp**. Do not merely count days. Examples: 96 hours before December 10 at 15:00 is December 6 at 15:00, so December 7 at 11:00 is too late; 192 hours before it is December 2 at 15:00, so December 2 at 20:04 is too late.
- For an `ANY ONE` stay/loyalty rule, query loyalty only if the stay-length branch fails; a listed gold/platinum tier can satisfy the alternative. Do not invent this exception when absent.

## Booking and modification
- For booking, validate availability, amount, guest overlap, advance window, and stay/loyalty conditions **only insofar as listed in this session**.
- For modification, locate the exact original reservation by guest name plus old check-in/out dates. Validate availability, cost difference, other overlaps, advance window, cutoff, and stay/loyalty rule when listed. Use the JSON values consistently in `modify_reservation`; do not silently substitute prose dates or modify a different reservation.

## Join check-in records to bookings
- `internal_get_room_checkin_details` maps rooms to **booking IDs**, not guest names. Resolve those IDs through `internal_get_booking_details` before deciding whether a named guest is checked in. Occupancy does not identify the guest, and absence of a name as a raw dictionary key proves nothing.
- Use this join for checkout, room service, and room changes. For checkout, verify key return and the current-time rule, then call `process_guest_checkout`; handle rewards through that action and report only verified results.
- For room changes, verify the accepted reason, change count, and required availability. Compute the upgrade fee from the original to requested type for remaining nights from the interaction date through checkout, excluding checkout night.

## Room service
- Validate room ID, order type, every item, and payment method with the internal validators; establish the guest/booking/room join; compute the fee with `internal_compute_room_service_order_fee`.
- For non-loyalty payment, supplied amount must meet the fee. For loyalty points, require at least `10 x fee` points; cash does not substitute for points. Pass the supplied amount consistently.
- Enforce the daily limit from the matched booking's `room_service[current_interaction_date]`, not from sparse raw order history. If that count is already at or above the maximum, decline without ordering; if the date is absent, count is zero. Confirm it belongs to the requested room/booking. Enforce service hours when listed.

## Other actions and replies
- Cancellation requires the exact confirmed reservation and its cutoff. Check-in requires the exact confirmed reservation, accepted ID type, age at least 18, and the listed time condition. Loyalty registration requires confirming the guest is not already enrolled.
- Reply concisely with the completed action and verified details, or the precise reason no action was taken.

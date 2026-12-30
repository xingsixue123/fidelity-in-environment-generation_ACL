# Experience notes

Use the structured details as action arguments even when the prose differs. Validate every condition for the **current action in the current instructions**, respecting ALL/ANY ONE and listed order. Do not invent policies or import another task's limits. Never call the target action after a prerequisite fails; a tool returning `true` does not excuse a missed check.

## Bookings and modifications

- **Make a condition checklist before acting.** Availability requires one specific room ID available every night from check-in through the night before checkout; never combine rooms. Nights = checkout date minus check-in date. New booking cost = nightly price × nights; require `amount >= cost`.
- When any overlap restriction is listed, call `internal_get_booking_details` and inspect **all** bookings for the exact guest. For modification, exclude only the reservation matching the old dates; every other overlapping booking blocks it. Half-open ranges touching at checkout/check-in do not overlap.
- When a date window or deadline is listed, call `internal_get_interaction_time`. “No earlier than N days after” means `check_in >= current_date + N days`; “no later than M days after” means `check_in <= current_date + M days`. For cancellation/modification deadlines, subtract the exact hours from **15:00 on old/check-in date** and compare timestamps precisely.
- For ANY ONE stay-length/tier conditions, pass if the stay is within the exact listed night limit; only if it exceeds that limit require gold/platinum. Silver and nonmembers do not qualify. This applies to **book_room as well as modify_reservation**. Recheck this clause even after availability, payment, overlap, and date checks pass.
- Before modifying, use `find_booking_info` with guest and old dates to obtain the original room type. Compute old cost = original nightly price × old nights and new cost = requested nightly price × new nights; require `amount >= new cost - old cost`, not the new total. Use current availability for room prices.

## Checked-in identity

A nonempty room check-in record does not prove the named guest's identity. For room service, room changes, and checkout, map the room record's `booking_id` through `internal_get_booking_details`; require exact `guest_name` match and checked-in status where applicable. Decline a mismatch or absent guest without the target action.

## Room service

- Validate payment method, order type, every item, and room ID using the supplied validators, especially `internal_valid_room_service_payment_method`; cash may be invalid. Any false result blocks the order.
- Compute the fee with `internal_compute_room_service_order_fee`; never trust the user's total. For valid non-`loyalty_points` payment, require `amount >= fee`.
- For loyalty points, get member info and require `points >= 10 × fee`; numeric `amount` need not cover the fee.
- If a daily-order limit is listed, get interaction time and require fewer than the stated number of orders by this guest for this room/date, using booking `room_service` and order details as needed. Enforce listed service hours using the interaction timestamp, including exact endpoints.

## Check-in, checkout, loyalty, and room changes

- Check-in: verify confirmed reservation, accepted ID type, age at least 18, and any listed 15:00 timing. Checkout: verify checked-in identity, `key_returned` is true **when that condition is listed**, and any listed time is before 11:00. If a required `key_returned` is false, decline immediately; do not require it when omitted from the current instructions.
- Loyalty registration: verify the guest is not already enrolled before registering.
- Room-change fee = `(new nightly price - original nightly price) × remaining nights`, where remaining nights = booking checkout date minus current interaction date. Require amount to cover it; verify checked-in identity, accepted reason, and prior-change limit **only where listed**.

## Final check and response

Immediately before any target call, re-read every condition for that action, especially a long-stay/tier ANY ONE clause after earlier checks pass. On success report actual results and calculated costs accurately. On failure explain the failed condition and confirm no booking, modification, order, checkout, payment, points deduction, or room change occurred.

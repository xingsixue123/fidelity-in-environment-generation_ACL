# Experience notes

Validate every condition for the **current action in the current instructions**, in its stated order and ALL/ANY ONE structure. Do not invent policies or reuse another task's limits. Use the structured details as action arguments even when the prose conflicts. Never call the target action after a prerequisite fails; a tool returning `true` does not excuse a missed policy check.

## Bookings and modifications

- Availability means **one specific room ID** is available on every night from check-in through the night before checkout. Do not combine different rooms. Nights = `check_out_date - check_in_date`; new booking cost = nightly price × nights. Require `amount >= cost`.
- For any listed overlap restriction, call `internal_get_booking_details` and inspect **all** bookings for the exact named guest. For modification, exclude only the reservation matching the old dates; every other overlapping booking blocks the change. Half-open ranges that touch at checkout/check-in do not overlap.
- When a date window or deadline is listed, call `internal_get_interaction_time`. “No earlier than N days after” means `check_in >= current_date + N days`; “no later than M days after” means `check_in <= current_date + M days`. For cancellation/modification deadlines, subtract the exact hours from **15:00 on old/check-in date** and compare timestamps precisely.
- For ANY ONE stay-length/tier conditions, pass if the stay is within the exact night limit; only if it exceeds the limit must loyalty tier be gold/platinum. Silver or no membership does not qualify.
- Before modifying, use `find_booking_info` with guest and old dates to get the original room type. Compute `old cost = original nightly price × old nights`, `new cost = requested nightly price × new nights`, and require `amount >= new cost - old cost` (not new total cost). Use current availability for both room prices.

## Checked-in identity

A nonempty room check-in record is not proof of the named guest's identity. For room service, room changes, and checkout, map the room record's `booking_id` through `internal_get_booking_details`; require exact `guest_name` match and checked-in status where applicable. Decline a mismatched or absent guest without calling the target action.

## Room service

- Validate payment method, order type, items, and room ID with the supplied validators. In particular, call `internal_valid_room_service_payment_method`; cash may be invalid. Any false result blocks the order.
- Compute the fee with `internal_compute_room_service_order_fee`; never trust the user's total. For valid non-`loyalty_points` payment, require `amount >= fee`.
- For loyalty points, get member info and require `points >= 10 × fee`; numeric `amount` need not cover the fee.
- If a daily-order limit is listed, get interaction time and require fewer than the stated number of orders by this guest for this room/date, using booking `room_service` and order details as needed. Enforce listed service hours using the interaction timestamp, including its exact endpoints.

## Check-in, checkout, loyalty, and room changes

- Check-in: verify confirmed reservation, accepted ID type, age at least 18, and listed 15:00 timing. Checkout: verify the guest is checked in, `key_returned` is true, and any listed time is before 11:00. If `key_returned` is false, decline immediately.
- Loyalty registration: verify the guest is not already enrolled before registering.
- Room-change fee = `(new nightly price - original nightly price) × remaining nights`, where remaining nights = booking checkout date − current interaction date. Require amount to cover it; verify checked-in identity, accepted reason, and prior-change limit when listed.

## Final check and response

Immediately before any target call, explicitly re-check **every** listed condition, especially a long-stay/tier ANY ONE clause after earlier checks pass. On success report actual results and calculated costs accurately. On failure explain the failed condition and confirm no booking, modification, order, checkout, payment, points deduction, or room change occurred.

# Experience notes

Validate the current action's constraints exactly, in their stated order and AND/OR structure. Never call the target action when a required condition fails. Use the structured details supplied by the user as action arguments, but verify prerequisites with tools. Do not invent extra hotel policies; input-validity checks supplied by the available tools still apply.

## Bookings and modifications

- A room type is available only if **one specific room** is available on every night from check-in through the night before checkout. Nights = `check_out_date - check_in_date`; booking cost = nightly price × nights.
- Require `amount >= booking cost` for a new booking.
- Whenever an overlap restriction is listed, use `internal_get_booking_details` to inspect **all** of the named guest's bookings, not just the reservation found by `find_booking_info`. For a modification, exclude only the exact old reservation being changed; any other overlapping booking causes rejection. Ranges that merely touch at checkout/check-in do not overlap.
- Whenever a check-in date window or cancellation/modification deadline is listed, call `internal_get_interaction_time` and apply its exact limits. “No earlier than N days after” means `check_in_date >= current_date + N days`; “no later than M days after” means `check_in_date <= current_date + M days`. For example, on December 2, a 7-day minimum makes December 4 too early.
- Apply a stay-length/loyalty-tier ANY ONE condition only when listed: either the new stay is within the stated night limit, or the guest has gold/platinum tier.
- For a modification, use the original reservation's actual room type and old dates. Compute `old cost = original nightly price × old nights`, `new cost = requested nightly price × new nights`, and require `amount >= new cost - old cost`. Use `find_booking_info` for the old reservation and full booking details for the separate overlap check.

## Verify checked-in guest identity

A nonempty check-in record for a room does not prove that the named guest is checked in. Use `internal_get_room_checkin_details` to get the room's `booking_id`, then `internal_get_booking_details` to confirm that booking's `guest` exactly matches `guest_name` and its status is checked in. Do this for room-service orders and room changes. If there is no matching checked-in guest, decline without the target-action call.

## Room-service orders

- Before ordering, use the supplied validity tools for the payment method and other input fields as appropriate. In particular, call `internal_valid_room_service_payment_method`; **do not assume cash is accepted**. A false validity result means decline, even if the pricing conditions pass.
- Use `internal_compute_room_service_order_fee`; never trust the user-supplied total as the computed cost.
- For any valid method other than `loyalty_points`, require `amount >= computed fee`.
- For loyalty points, use `internal_get_loyalty_member_info` and require balance >= **10 × computed fee**. The numeric `amount` need not cover the fee. Do not claim points were deducted unless the order succeeds.
- When a daily limit is listed, obtain the interaction date and require fewer than 3 existing orders by the named guest for that specific room on that date. Use the booking's `room_service` data and order details when useful.
- Enforce service hours only when listed, using `internal_get_interaction_time`.
- Decline immediately when any applicable condition fails; do not place the order anyway.

## Room changes

The additional fee is:

`(new room type's nightly price - original room type's nightly price) × remaining nights`

Remaining nights = `check_out_date - current_interaction_date`. Use the original type from the guest's booking and prices from `show_available_rooms` or `show_room_change_options`. Require `amount >= additional fee`. Example: on December 2 with December 4 checkout, changing an $80 single to a $110 double costs `(110 - 80) × 2 = $60`; $50 is insufficient.

Validate the reason with `internal_valid_room_change_reason`, prior room-change count, or room availability only when those conditions appear in the current instructions.

## Responses

After success, report the actual result and calculated fee accurately. After a failed prerequisite, explain the failure and confirm that no booking, modification, order, payment, or room change was made.

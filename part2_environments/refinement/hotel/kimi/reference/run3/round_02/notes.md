# Experience notes

Follow the constraints for the current action exactly: verify every required condition, and do not add requirements that are absent from that action's instructions. Never call the target action when a condition fails.

## Verify the checked-in guest's identity

A nonempty check-in record for the requested room does **not** by itself prove that the named guest is checked in. Use `internal_get_room_checkin_details` to find the room's `booking_id`, then `internal_get_booking_details` to confirm that booking's `guest` exactly matches `guest_name` and its status is checked in. Do this for room-service orders and room changes. If there is no matching checked-in guest, decline and make no target-action call.

## Room-service orders

- Use `internal_compute_room_service_order_fee` for the requested items; do not trust the user-supplied total as the computed cost.
- For cash, card, or any method other than `loyalty_points`, require `amount >= computed fee`.
- For loyalty points, require the named guest's balance to be at least **10 × computed fee**. The numeric `amount` need not cover the fee when paying with points. Do not claim points were deducted unless the order succeeds.
- When the current instructions impose a daily order limit, obtain the interaction date and count the named guest's orders for that specific room on that date. Use the booking's `room_service` data and, when useful, order details; require fewer than 3 existing orders before placing another.
- Enforce service hours only when listed for the current action, using `internal_get_interaction_time`.
- Decline immediately if any applicable condition fails; do not place the order anyway.

## Room changes: calculate the fee carefully

The additional fee is:

`(new room type's nightly price - original room type's nightly price) × remaining nights`

Remaining nights run from the current interaction **date** through the night before `check_out_date`; equivalently, use `check_out_date - current_date` as the number of nights. Use the original type from the guest's booking and prices from `show_available_rooms` or `show_room_change_options`.

Require `amount >= additional fee`. For example, with a December 2 interaction and December 4 checkout, there are **2 remaining nights**. Changing an $80 single to a $110 double costs `(110 - 80) × 2 = $60`, so an offered $50 is insufficient: decline without calling `request_room_change`.

Only validate the reason, prior room-change count, or room availability when those conditions appear in the current instructions.

## General

Use the structured details supplied by the user as action arguments, but verify prerequisites with tools. After a successful action, report its actual result and calculated fee accurately. After a failed prerequisite, clearly explain the failure and confirm that no change/order was made.

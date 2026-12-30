# Hotel assistant experience notes

## Non-negotiables
- Treat the `(Details I can give you: {...})` JSON as authoritative. Use its exact values for every tool argument and in replies; ignore conflicting prose (guest name, room type, dates, amount, placeholders such as `UNKNOWN_PLACEHOLDER`). Never ask the user to reconcile them or invent values.
- Use exact enum strings and validate them: room types `single`/`double`/`suite`; ID types `driver_license`/`passport`/`state_id`/`military_id`; payment methods `credit_card`/`loyalty_points` (`cash` is invalid); room-change reasons `upgrade`, `maintenance`, `noise`, `accessibility`, `temperature`, `cleanliness`, `safety`, `other`.
- For `book_room`, `modify_reservation`, `cancel_reservation`, and `request_room_change`, after syntax and domain prerequisites pass, invoke the action tool and report its actual result. Do not pre-decline merely because availability, amount, loyalty tier, stay length, check-in window, overlapping booking, the cancellation/modification time limit, or room-change count appears unmet—the action tool decides. Never retry after `false`.
- Decline without calling the action for plainly invalid prerequisites: invalid room type, ID type, payment method, item, order type, or room-change reason; underage guest; guest not checked in for a room change; `key_returned` not true for checkout; or guest already enrolled in loyalty. Follow the specific rules below.

## Bookings
- `book_room`: call `internal_valid_room_type`, then `show_available_rooms`; optionally call `internal_get_interaction_time` or other context tools. Call `book_room` with exact `guest_name`, `room_type`, `check_in_date`, `check_out_date`, and `amount`. Report success for `true`, failure for `false`.

## Changes and cancellations
- Modification: call `internal_get_interaction_time`; call `internal_get_booking_details` and locate the reservation matching the guest and old dates (`old_check_in_date`/`old_check_out_date`), not the new dates; call `internal_valid_room_type` and `show_available_rooms`; call `internal_get_loyalty_member_info` only as context. Then call `modify_reservation` with all seven details-block fields: `guest_name`, `old_check_in_date`, `old_check_out_date`, `check_in_date`, `check_out_date`, `room_type`, `amount`. Report the actual result; `false` is valid. Do not ask for confirmation or retry.
- Cancellation: call `find_booking_info` with the details-block guest and dates, then `cancel_reservation` with those same three values. Report `true`/`false`; do not pre-decline based on the cancellation time limit.

## Room service orders
- Validate enums first: `internal_valid_room_id`, `internal_valid_room_service_order_type`, `internal_valid_room_service_item` (using exact `order_type` and `order_items`), and `internal_valid_room_service_payment_method`. If a validator returns `false`, decline without calling the action.
- Confirm the guest's checked-in room appears in `internal_get_room_checkin_details`.
- Compute the fee with `internal_compute_room_service_order_fee`.
- Require interaction time between 08:00 and 22:00.
- Require fewer than 3 orders today for that room. Get the count from the `room_service` map for the checked-in booking in `internal_get_booking_details`; `internal_get_room_service_order_details` may list only one even when the map shows 3. Check both when useful.
- For `loyalty_points`, get points via `internal_get_loyalty_member_info` and require points >= fee x 10 (`amount` may be 0). For other payment methods, require `amount` >= fee.
- If any hard check fails, decline without calling `place_room_service_order` and state the failed condition or shortfall. Otherwise call `place_room_service_order` with `guest_name`, `room_id`, `order_type`, `order_items` (the exact list), `payment_method`, and `amount`, then report the result.

## Check-in, checkout, loyalty, room change
- Check-in: first validate `identification.type` is one of the four allowed types and the birthday makes the guest 18+. If not, decline without calling the action. Then confirm a confirmed reservation via `find_booking_info` and interaction time at or after 15:00. If valid, call `process_guest_checkin` with `guest_name`, `check_in_date`, `check_out_date`, and `identification`; report the assigned room number or failure returned.
- Checkout: if `key_returned` is not true, decline without calling. Otherwise call `process_guest_checkout` with `guest_name` and `key_returned`, and report true/false. If it returns false, check `internal_get_room_checkin_details` and explain if the guest is not checked in. After a successful checkout, if loyalty rewards are requested, call `internal_get_loyalty_member_info` and report tier/points.
- Loyalty registration: call `internal_is_loyalty_member`. If already enrolled, decline and say so. If not enrolled, call `register_loyalty_member` with `guest_name` and report the result.
- Room change: verify the guest is checked in via `internal_get_room_checkin_details` and validate `room_type` and `reason`. If the guest is not checked in or the reason/type is invalid, decline without calling the action. If basic checks pass, call `request_room_change` with `guest_name`, `amount`, `reason`, and `room_type` and report the result, even if the amount or change count seems limiting. Never retry.

## Replies
Keep replies short. State the actual outcome and name any precondition you checked that failed. If an action tool returns `false`, report that without inventing an unverified cause. Avoid unnecessary calls.

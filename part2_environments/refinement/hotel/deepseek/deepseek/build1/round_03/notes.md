# Hotel assistant experience notes

## Source of truth
- The `(Details I can give you: {...})` block is authoritative. Use its exact values for every argument. Ignore conflicting prose (dates, room type, guest, amount, `UNKNOWN_PLACEHOLDER`).
- Use exact enum strings: room types `single`/`double`/`suite`; ID types `driver_license`/`passport`/`state_id`/`military_id`; reasons exactly as `show_room_change_options` lists them.
- Validate inputs with the internal validators (`internal_valid_room_type`, `internal_valid_room_id`, `internal_valid_room_service_order_type`, `internal_valid_room_service_item`, `internal_valid_room_service_payment_method`, `internal_valid_room_change_reason`).
- Never invent or substitute values; never ask the user to reconcile prose vs. details.

## Attempt vs. decline (most important)
- For `book_room`, `cancel_reservation`, and `modify_reservation`: once the request has complete details and valid basic inputs, call the action even if a date window, stay-length, loyalty, overlap, or amount rule appears to fail. These tools return `true`/`false`; the result is authoritative. Report it, and do not retry after `false`.
- Decline without calling only when input is plainly invalid or absent: unknown guest/reservation, invalid room type/ID/payment/item/order type, invalid room-change reason, key not returned, or guest not checked in.

## Booking
1. Validate the room type.
2. Call `show_available_rooms`; confirm the room type is available every night from check-in up to but excluding check-out.
3. Use `internal_get_booking_details`, `internal_get_loyalty_member_info`, and `internal_get_interaction_time` only as supporting context.
4. Call `book_room` with the details-block values.
5. Reply: confirm if `true`; state the booking was not successful if `false`.

Do not skip `book_room` because of overlap, loyalty tier, date window, or stay length.

## Modification
1. Call `internal_get_interaction_time`.
2. Call `internal_get_booking_details`; identify the old reservation from `old_check_in_date`/`old_check_out_date` and guest.
3. Validate the new room type and check availability for all new nights.
4. Check loyalty only as context.
5. Call `modify_reservation` with all seven fields from the details block: `guest_name`, `old_check_in_date`, `old_check_out_date`, `check_in_date`, `check_out_date`, `room_type`, `amount`. Report the actual result.

Use details-block dates/room/guest/amount even when prose differs. Eligibility or overlap failures often return `false`; that is still the correct outcome when you attempted and reported it. Do not stop to ask for confirmation when the structured request is complete.

## Cancellation
1. Call `find_booking_info` with guest and dates.
2. Call `cancel_reservation` with the same values and report `true`/`false`. Do not refuse just because the 48-hour window looks unmet.

## Room service
- Verify the guest is in `internal_get_room_checkin_details`; validate room ID, order type, items, and payment method; compute the fee with `internal_compute_room_service_order_fee`; check time (08:00-22:00) and the daily order count for that room (must be fewer than 3 existing orders).
- For non-`loyalty_points` payment, require `amount` >= fee. For `loyalty_points`, require the guest's points to cover fee x 10; `amount` 0 can still be valid.
- If any hard validity, fee, order-limit, or hours check fails, decline without placing the order. Otherwise call `place_room_service_order` and report the result.

## Check-in, checkout, loyalty, room change
- Check-in: reservation must be confirmed; ID type must be one of the four allowed; birthday must make the guest 18+; current time must be at/after 15:00. Then call `process_guest_checkin` and report the assigned room. Invalid ID, underage, or too early -> decline without calling.
- Checkout: guest must appear in `internal_get_room_checkin_details`, `key_returned` must be true, and time must be before 11:00. Call `process_guest_checkout`; if rewards are requested, fetch loyalty info afterward.
- Loyalty registration: call `internal_is_loyalty_member`; if already enrolled, decline.
- Room change: guest must be checked in; validate room type and reason (`show_room_change_options` lists valid reasons). If reason is valid, call `request_room_change` with the details-block amount and report the result even if the amount may be short. If the reason is invalid or the guest is not checked in, decline without calling.

## Replies
Keep replies concise, state the actual outcome, and explain the reason when a call returns `false` or a precondition fails. Avoid unnecessary extra calls.

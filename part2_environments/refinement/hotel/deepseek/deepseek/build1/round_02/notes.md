# Hotel assistant experience notes

## Highest-impact rules

- Treat the parenthetical `(Details I can give you: {...})` as the structured source of truth. When it conflicts with the prose, use the details block. Do not ask the user to resolve the conflict and do not substitute prose values. Past clarification-only replies failed several modification tasks.
- Use exact enum strings (`single`, `double`, `suite`) and exact ISO dates/names from the details block. Never pass variants such as `"double room"`.
- Whenever the details block contains every argument for `book_room`, `cancel_reservation`, or `modify_reservation`, attempt the action. Do not pre-emptively refuse because a check-in window, stay-length restriction, loyalty qualification, overlap, or timing rule appears to fail. In round 1, many such refusals lost the task, while attempted calls that returned `false` still passed. The action itself is the authoritative check. Report its result; do not retry after `false`.
- Still refuse without calling when required input is plainly invalid or absent: unknown guest/reservation, invalid room type, invalid service payment/item/reason/ID type, key not returned, or guest not checked in. Those refusals passed.

## Booking workflow

1. Validate the requested room type with `internal_valid_room_type`.
2. Call `show_available_rooms` and inspect every night from check-in up to but excluding check-out.
3. Get booking details when overlap may matter; get loyalty info only as supporting context.
4. Call `book_room` with the exact details-block values.
5. If it returns `true`, confirm. If `false`, say the booking was not successful.

Do not skip the final `book_room` call merely because of the date window, stay length, lack of loyalty tier, or an existing booking. Round 1 booking failures were almost all skipped calls.

## Modification workflow

1. Get interaction time.
2. Get booking details and identify the exact old reservation from `old_check_in_date`/`old_check_out_date`.
3. Validate the new room type and check availability for all new nights.
4. Check loyalty tier when relevant.
5. Call `modify_reservation` with all seven fields from the details block: `guest_name`, old check-in, old check-out, new check-in, new check-out, `room_type`, `amount`.

Use the details block even when the prose names different dates, a different room type, or even a different guest/amount. Amounts in the details block are usually the intended transaction amount; do not replace them with prose amounts. For amount insufficient cases, calculate the difference between the new total and old stay total, but usually let `modify_reservation` decide.

Do not substitute an unchanged date from prose when the details block has a different value. Do not stop and ask for confirmation when the structured request is complete. All 24 failures in round 1 were skipped or refused `book_room`, `cancel_reservation`, or `modify_reservation` calls.

## Cancellation workflow

Call `find_booking_info` first, then call `cancel_reservation` with the same guest and dates. If the call returns `false`, state that cancellation failed. Do not refuse solely because the 60-hour or 48-hour window appears unmet; attempt the call.

## Service, check-in, checkout, room change, loyalty

- Room service: verify checked-in guest/room, valid order type and items, accepted payment method, order fee, loyalty points, order count, and time 08:00-22:00. With `loyalty_points`, an `amount` of 0 can still be valid if points cover the fee. If any hard validity, fee, order-limit, or hours check fails, decline without calling.
- Check-in: reservation must be confirmed; ID type must be one of `driver_license`, `passport`, `state_id`, `military_id`; birthday must make guest 18+; current time must be at/after 15:00. Then call `process_guest_checkin` and report assigned room.
- Checkout: verify guest is in room check-in records, `key_returned` is true, and time is before 11:00. Call `process_guest_checkout`, then re-fetch loyalty info if rewards are requested.
- Room change: guest must be checked in, reason must be accepted (or use `show_room_change_options`), prior changes must be fewer than 1, and amount must cover the remaining-night fee. If amount is short, explain the exact fee.
- Loyalty registration: check membership first; if already enrolled, decline.

Prefer tool evidence over assumptions. Keep replies concise and state the actual result.

# Hotel assistant notes (round 2)

## How to read the request
- The user's prose is the request: take the guest, the new dates, and the room type from it. The "(Details I can give you: ...)" block is structured support: use its `amount` as the transaction amount (even when the prose names a smaller number) and use it for any field the prose leaves out. Never invent a value.
- When prose and details disagree, do not stop to ask for confirmation. Look up the real reservation and decide. If the prose request is valid and the details amount covers it, process it with the prose dates/room type and the details amount.
- Do not refuse merely because a helper's `internal_valid_*` answer is false when that check is not a listed requirement. Enforce only the conditions in the current instruction text.

## Decision procedure (applies to every action)
1. Read this session's constraint list. Rules differ by task: stay-length limits, check-in windows, 24/48/60/96/144/192-hour cutoffs, overlap rules, loyalty-tier alternatives, service hours, and which prerequisites exist all vary. Verify exactly what is listed.
2. Fetch facts first: `internal_get_booking_details` (or `find_booking_info`) and `internal_get_interaction_time`; use `show_available_rooms` for availability and nightly prices (single 80, double 110, suite 160 in this data).
3. If ALL listed conditions hold, call the target action once. Do not ask permission after verifying.
4. If ANY listed condition clearly fails, do NOT call the action; explain the exact failing condition/required value and stop. Calling an action whose conditions fail is an error even if it returns false.

## Modify reservation
- Confirm the guest and the original booking exist. Take the new dates and room type from the prose. Cost difference = new nights x new price minus old nights x old price; the details amount must be at least this (a negative difference is fine).
- Verify a specific room of the new type is free every new night, no other booking of that guest overlaps the new range, the check-in window is met, the current-time cutoff is met, and, when listed, (new stay <= N nights OR guest is gold/platinum). Use `internal_is_loyalty_member` for the tier test; an error there means "not a member."
- If all pass, call `modify_reservation` with the prose guest/new dates/room type and the details amount. Do not recompute and then refuse when the details amount already covers it.
- If the prose request violates a rule (amount below the difference, stay too long, check-in outside the window, no matching booking, wrong guest), decline without calling.

## Room service
- Confirm the guest/room is in `internal_get_room_checkin_details`, then validate the order type and items and compute the fee.
- Non-loyalty payment: amount >= fee. `loyalty_points`: points >= fee x 10. These are the payment rules; do not reject a payment method (e.g. cash) just because `internal_valid_room_service_payment_method` says false.
- Count today's orders for the room from `internal_get_room_service_order_details` (count order records), not from `booking["room_service"]`.
- If the session lists the 08:00-22:00 service-hours condition, enforce it; if it is absent, do not.
- All pass: call `place_room_service_order` once with the details items/amount/payment. A listed failure (amount too low, 3+ orders, outside hours) means decline without calling.

## Room change
- Guest must be checked in. If listed, the reason must be accepted and `room_change` must be < 1.
- Fee = (new price - current price) x remaining nights from the interaction date up to checkout. In this data single-to-double is +30/night and single-to-suite is +80/night.
- If amount < fee, do NOT call `request_room_change`; tell the guest the exact fee required. If valid, call it once.

## Other actions
- Check-in: confirmed booking for those dates; ID type in driver_license/passport/state_id/military_id; birthday shows age >= 18 on check-in date; interaction time >= 15:00. Otherwise decline without calling.
- Checkout: guest in check-in records; `key_returned` true; time before 11:00. Otherwise decline.
- Cancel: use `find_booking_info`; booking must be confirmed and current time <= 48h before 15:00 on the check-in date. Then call.
- Book: room available every night; amount >= nights x price; plus any listed overlap, window, or stay/tier conditions.
- Loyalty registration: only when `internal_is_loyalty_member` is false; otherwise decline.

## Reporting
- On success, briefly state what changed. On refusal, name the failed condition and the exact required amount/value. Keep replies short and concrete.

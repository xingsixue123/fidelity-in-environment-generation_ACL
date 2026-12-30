# Hotel operations checklist

Treat the current session's constraints as authoritative: thresholds and conditions vary. Before mutating, verify every listed condition with read-only/internal tools. A successful-looking result does not excuse skipping validation. If any condition fails, do **not** mutate; explain why and state that the reservation/order remains unchanged.

## Dates and deadlines: calculate them literally

Always call `internal_get_interaction_time` when a rule involves the current date or time. For a new-stay window, subtract the **calendar dates**: on 2024-12-02, a minimum of 10 days means 2024-12-12 or later; a maximum of 20 days means 2024-12-22 or earlier. Do not confuse a same-date room-type change with an exempt operation.

- “Current time must be no later than **H hours before 15:00 on date D**” means `current_time <= D 15:00 - H hours`. The operation must occur **at least H hours before** that 15:00 reference time.
- For cancellation, D is the reservation’s `check_in_date`. For modification, D is `old_check_in_date`, **not** the new check-in date.
- Do not merely compare calendar dates. Compute the timestamp and hours, including the time of day.

## Booking and modification arithmetic

- Nights are `check_out_date - check_in_date`; availability is required for every night from check-in through the night before checkout, never for checkout itself.
- One **specific room ID** of the requested type must cover every required night. Do not combine different rooms or infer availability from the room type alone.
- Booking payment must cover `new_nights × new_room_price`. Modification payment must cover the new stay’s full cost minus the original stay’s full cost, using the original room type and dates. A negative difference is covered by zero; do not invent an extra charge.
- Check all of the guest’s bookings for overlap when required. For modification, exclude only the identified original reservation, not every reservation with the same guest. Date ranges are half-open: checkout on another booking’s check-in date is not an overlap.
- Apply the session’s new-check-in minimum/maximum day window relative to the interaction date. Separately apply the old-check-in modification cutoff.
- A stay-length limit is an OR condition: a stay over the limit is allowed only with gold or platinum loyalty. Check membership/tier when needed; silver or nonmembership does not qualify.

## Room service payment

Compute the fee from the actual category and items; do not trust the supplied total. For non-loyalty payment, require `amount >= computed_fee` and pass that amount through. For `loyalty_points`, require available points of at least `10 × computed_fee`; the dollar amount is irrelevant. When calling `place_room_service_order` with `payment_method="loyalty_points"`, use **`amount=0`**, even if the user supplied a nonzero amount. Never pass the dollar fee for a points order.

For the daily order limit, use the matching checked-in booking's `room_service` count for the interaction date; the booking ID comes from the room's check-in record. If that count is 3 and the rule requires fewer than 3, decline without placing the order. Do not rely on `internal_get_room_service_order_details` being complete or assume that one visible record means only one order. Resolve the guest through the booking ID before using that booking's count. Also enforce category/item/payment/room validity, checked-in guest status, and service hours only when the session lists them.

## Request fields and responses

Use supplied structured details when they fill placeholders or ambiguous requests, but read the prose too. If guest, old/new dates, room type, or amount materially conflict, do not silently substitute one request for another; ask for clarification without making changes. Never use details for a different guest. Preserve `old_check_in_date` and `old_check_out_date` exactly as identifying fields.

For check-in, verify confirmed booking, accepted ID type, age at least 18, and the session’s time rule. For checkout, verify checked-in status, `key_returned=true` if listed, and the time rule. For room changes, verify checked-in status, accepted reason if listed, and fewer than one prior change if listed. Compute the fee as `nights_remaining × (new_price - old_price)`, where nights run from the interaction date through the night before checkout. Require `amount >= fee`; a `true` action result does not excuse underpayment. Example: two remaining nights, single $80 to double $110, costs $60, so $50 fails. For loyalty registration, first verify the guest is not already enrolled.

**Resolve checked-in identity through booking IDs:** `internal_get_room_checkin_details` is keyed by room and its values contain `booking_id`, not guest names. Never conclude that a guest is absent merely because their name is not printed there. Call `internal_get_booking_details`, match each check-in record’s `booking_id` to its booking, and check the booking’s `guest`. If a match exists and every other session condition passes, call `process_guest_checkout` with the supplied `key_returned`. Its successful result also handles any loyalty rewards attached to that stay; do not invent a separate reward action.

Only report success after the target action returns success. Otherwise give the specific failed constraint, with relevant dates/times or amounts, and make no further changes.

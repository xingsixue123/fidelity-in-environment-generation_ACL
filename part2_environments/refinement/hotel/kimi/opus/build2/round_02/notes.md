# Hotel assistant experience notes

Follow the session's instructions exactly: they vary between tasks. Read the constraints for the requested action every time; do not assume a condition from another task applies. Use only the verification calls needed for the listed conditions and tool-input validation. Never call the target action when a condition fails, even to test it. Stop at the first decisive failure, explain the specific reason, and make clear that nothing was changed. A `true` result does not excuse skipping validation, and a `false` result must not be followed by claims of success.

## General calculations

- Nights are `[check_in_date, check_out_date)`: require one specific room to be available on every night, excluding checkout day. Do not substitute different rooms on different nights.
- Calculate costs from the room prices and exact night counts; do not assume the user's stated amount is correct.
- For date/time cutoffs, use `internal_get_interaction_time`. Compare precisely with 15:00 check-in, 11:00 checkout, and the stated 48- or 96-hour window. Also enforce the stated 1-to-30-day booking/modification window when present.
- Check all bookings for date overlap, excluding only the reservation being modified where the rule says so. Two stays overlap when each starts before the other's checkout; touching at checkout/check-in does not overlap.
- For an OR condition, one satisfied branch is enough. Check loyalty tier only when needed; use the actual tier, not merely whether the guest is a member.

## Reservation modification pitfalls

For reservation modifications, also enforce any listed check-in window and old-check-in cutoff. Verify availability first, then calculate the required amount as:

`new room nightly price × new nights − original room nightly price × original nights`.

The supplied amount must cover this **difference**, not necessarily the full new-stay price. Retrieve the original booking to obtain its room type and dates.

Then enforce every other listed condition. In particular, some tasks allow a modified stay of at most 2 nights unless the guest is gold/platinum; other tasks use 10 nights. A nonmember or silver guest cannot use the loyalty exception. For example, a 3-night modification by a nonmember must be declined under a 2-night rule even if availability and payment are sufficient. Do not modify it and do not rely on the target tool to reject it.

If checkout is December 14, December 13 must be available. If the suite is available only December 10–12, a December 10–14 stay fails immediately. Also check the amount: changing a 2-night double at $110 to a 4-night suite at $160 requires $640 − $220 = $420, so $320 is insufficient. Decline rather than calling `modify_reservation`; never silently shorten the stay or choose different dates from the request.

## Room service

Confirm the guest/room is checked in, compute the actual fee with `internal_compute_room_service_order_fee`, and validate the order type, items, room ID, and payment method with the relevant internal validators.

- Cash/card: supplied amount must be at least the computed fee.
- Loyalty points: retrieve the member's current points and require `points >= 10 × computed dollar fee`. The user's dollar amount does not replace this points check. Thus a $15 order needs 150 points; 250 points is enough. Only report points deducted after successful placement.
- When listed, count that guest's orders for that room on the current interaction date and require fewer than 3. When listed, verify service time is within the stated inclusive 08:00–22:00 window; outside it, decline without placing the order.
- Do not invent extra constraints when these conditions are absent from the current instructions, and avoid unrelated lookups. If all actual conditions pass, place the order exactly as requested.

For successful actions, call the target once with the user's exact values and give a concise confirmation. For failures, give the unmet condition and required correction without performing any action.

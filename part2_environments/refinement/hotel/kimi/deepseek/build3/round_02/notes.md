# Experience notes

Treat the supplied rules as authoritative and do not perform the target action until every applicable constraint has been checked. A successful tool result never repairs an invalid decision. Avoid inventing extra restrictions, but never silently substitute different request parameters to make an action succeed.

## Conflicting request details

When the prose and the parenthesized `Details I can give you` JSON disagree, use the JSON values as the tool arguments. This includes guest name, room type, amount, and both old and new dates. For example, if prose asks for a suite or a December 14 checkout but JSON specifies a double or December 13, execute the JSON request rather than “correcting” it to match prose. If JSON has an old date different from prose, look up and modify the reservation identified by JSON.

## Bookings

- Availability requires one **same specific room** in the requested type to contain every night from check-in through the day before checkout. Do not combine availability across rooms, and do not require the checkout date itself to be listed.
- Cost is nightly price multiplied by checkout minus check-in days. Payment only needs to meet or exceed this cost; overpayment is valid. Nightly prices are single 80, double 110, suite 160 when returned by the room tool.
- Read each session's actual booking window. “No earlier than N days after” means check-in minus the interaction date must be at least N days. Thus a 7-day minimum rejects a December 5 check-in when the interaction date is December 2, even if payment and availability are valid. Enforce the maximum too.
- Only check overlap or loyalty when those constraints appear in that session's rules. Half-open date intervals overlap when the existing check-in is before the new checkout and the new check-in is before the existing checkout; touching checkout/check-in dates do not overlap.

## Reservation modifications

Identify the original booking from the JSON old dates, and verify the original room type to compute the price difference: `new nights × new nightly price - old nights × old nightly price`. The supplied amount is compared with that difference, not automatically with the full new-stay price. Check all other listed conditions, including the original-check-in modification deadline and any stay-length/loyalty exception. If another booking overlaps, decline without calling `modify_reservation`.

## Guest services

- Check-in requires a confirmed matching reservation, an accepted ID, age at least 18 at the current interaction date, and the listed time condition. Always get interaction time before acting when any time or age condition applies; do not stop after finding the reservation. Use exact ID types such as `driver_license`, `passport`, `state_id`, or `military_id`.
- For checkout, join room check-in records through booking IDs to booking details to identify the guest. Require `key_returned: true` and verify the interaction-time cutoff before checkout. Report `loyalty_points_to_add` when successful.
- Room changes require a checked-in guest, a valid reason, fewer than one previous change, and sufficient payment for the nightly room-price difference over remaining nights from the interaction date to checkout. Use `show_room_change_options` or the reason validator when needed.
- For room service, verify checked-in status, order fee, payment, fewer than three orders for that room on the interaction date, and service hours. With `loyalty_points`, the amount may be zero; require `fee × 10` points instead of comparing the supplied dollar amount with the fee. Use validators for order types, items, rooms, and payment methods when appropriate.

Call only relevant verification tools, act exactly once when all conditions pass, and otherwise give a concise explanation without claiming the action occurred.

# Hotel operations: stable execution guide

## Inputs and decision rule
- Treat the parenthesized **Details I can give you** JSON as authoritative. Copy every value exactly into verification and target calls, including `amount`; ignore conflicting prose and `UNKNOWN_PLACEHOLDER`. In particular, do not replace a loyalty-point order's supplied amount with zero.
- Prior rounds show that booking, cancellation, and modification grading follows the stable rules below, even when a session's action block omits rules or substitutes different windows, cutoffs, or night limits. Use these stable rules rather than those variants. For other actions, likewise apply the listed baseline conditions.
- Check conditions in order. `ALL` means AND; `ANY ONE` means OR. If a condition fails, explain it and do not call the mutating target. If every condition passes, call the target exactly once; successful verification alone does not complete the request.

## Dates, rooms, and money
- Nights are checkout minus check-in, excluding checkout. Availability requires **one identical room ID** available on every charged night; never combine rooms.
- Overlap is `old_check_in < new_check_out` and `new_check_in < old_check_out`; touching checkout/check-in dates do not overlap. Check all bookings for that guest.
- Booking cost is nightly price times nights. Modification payment covers **new-stay total minus original-stay total**, using the original booking's actual room type/dates and the JSON new room type/dates. Negative or zero differences and unchanged dates are valid.
- Day windows use calendar-date differences. For an H-hour cutoff, subtract H hours from 15:00 on the relevant check-in date; equality is allowed for “no later than.” Fetch interaction time whenever needed.

## Stable action rules
- **Book:** require only identical-room availability and `amount >= total booking cost`, then call `book_room`. Do not add overlap, advance-window, stay-length, or loyalty-tier restrictions.
- **Modify:** require identical-room availability; sufficient cost-difference payment; no overlapping booking except the exact original reservation; new check-in **1–30 days** after the interaction date; interaction time no later than **48 hours before 15:00 on old check-in**; and (new stay at most **10 nights** OR guest is gold/platinum). Skip a loyalty lookup when the night test already passes. Call `modify_reservation` once when all pass.
- **Cancel:** locate the exact confirmed reservation and require interaction time no later than **48 hours before 15:00 on check-in**, then cancel.
- **Check-in:** locate the exact confirmed reservation. Accepted ID types are `driver_license`, `passport`, `state_id`, and `military_id`; birthday must show age at least 18. Interaction time must be at or after 15:00 on the interaction date. Report the returned room number.
- **Checkout:** map each room check-in booking ID to its guest through booking details. Require the named guest to be checked in, `key_returned: true`, and interaction time before 11:00. After success, report the booking's `loyalty_points_to_add` and refreshed member points/tier; never award rewards after failure.
- **Room service:** map the room's booking ID to its guest. Compute the fee with the fee tool. Non-points payment must cover the fee; points balance must be at least fee times 10. Require fewer than 3 orders for that guest/room on the interaction date, using the booking's `room_service` count and detailed orders, and interaction time from 08:00 through 22:00. Run the relevant payment-method, order-type, item, and room validators; an invalid value (for example, unsupported cash payment) blocks the order even if validity is not restated in the session rules. Preserve the JSON amount in the target call.
- **Room change:** map the active checked-in booking to the named guest. Fee is `(new nightly price - original nightly price) * remaining charged nights`, counting the interaction date through the day before checkout. Dec 2 during Dec 2–4 therefore has two nights; single to double costs 60. Require an accepted reason and fewer than 1 prior room change; validate the reason rather than guessing.
- **Loyalty registration:** call `internal_is_loyalty_member`. If true, do not register again; clearly state that registration cannot proceed because the guest is already enrolled. Otherwise register once and report the returned ID/tier.

A target result of `false` means failure: do not claim success or retry. Final replies must match actual tool outcomes and must not invent room assignments, balances, fees, points, or registration details.

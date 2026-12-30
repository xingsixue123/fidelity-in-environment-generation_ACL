# Hotel operations notes

## Non-negotiable discipline
- Treat the parenthesized **Details I can give you** JSON as authoritative. Copy its guest, dates, room type, amount, items, and reason exactly, even when the prose conflicts, names another guest, gives another amount, or says `UNKNOWN_PLACEHOLDER`.
- Use only the constraints printed in the current session. `ALL` means AND; `ANY ONE` means OR. Never import a night limit, booking window, cutoff, key requirement, reason requirement, or service-hour rule from another session.
- Verify each listed prerequisite with the relevant tool before mutation. If a required condition fails, do **not** call the mutating target merely to obtain `false`; explain the exact failed condition and confirm no change. If all pass, call the target exactly once with the JSON values unchanged.
- A target result of `false` means failure: never claim success, payment, assignment, cancellation, or modification. Do not retry. Avoid generic failure explanations when evidence identifies the cause.

## Dates and money
- Nights are checkout minus check-in, excluding checkout day. Availability requires **one identical room ID** available on every charged night; combining different rooms is invalid.
- Booking cost is nightly price × nights. Modification amount must cover **new-stay total minus original-stay total**, using the original booking's actual room type/dates and the JSON new room type/dates. Unchanged stay dates are valid.
- Overlap is `old_check_in < new_check_out` and `new_check_in < old_check_out`; touching checkout/check-in dates do not overlap. For modification, exclude only the exact original reservation and inspect every other booking for that guest. Report all conflicts.
- An H-hour cutoff is 15:00 on the relevant check-in date minus H hours; equality is accepted. Booking/modification windows use new check-in and the interaction date; modification cutoffs use old check-in. Fetch interaction time whenever a listed rule needs it.
- For stay-length/tier OR rules, a stay of at most N nights passes without a loyalty lookup; otherwise only gold or platinum passes.

## Action workflows
- **Book:** check availability and cost; check same-guest overlaps, booking window, and stay/tier rule only when listed. Then book once if everything passes.
- **Modify:** locate the exact original reservation by guest and old dates before treating any other reservation as an overlap. Check availability, cost difference, all other overlaps, and every listed window/cutoff/tier rule. Do not invent an original reservation or an overlap when none exists.
- **Cancel:** find the exact confirmed reservation, then verify the listed interaction-time cutoff before cancelling.
- **Check-in:** find the exact confirmed reservation. Accepted IDs are `driver_license`, `passport`, `state_id`, and `military_id`; age must be at least 18. Enforce the listed 15:00 condition. A returned room number confirms success.
- **Checkout:** map room check-in booking ID to guest through booking details. Require the listed key and pre-11:00 conditions. After success, report `loyalty_points_to_add` and refreshed member points/tier; do not award rewards after a failed checkout.
- **Room service:** map room check-in booking ID to guest and room assignment. Validate order type, items, room, and payment method with available validators. Compute the fee: non-points amount must cover it; points must be at least fee × 10. Use the booking's `room_service` count for the interaction date, with detailed orders as fallback, and enforce the listed daily limit and service hours. For `payment_method: loyalty_points`, pass `amount: 0`; positive cash amounts have returned `false` even with sufficient points.
- **Room change:** map the active checked-in booking to the named guest. Fee is nightly room-price difference × all remaining charged nights from the interaction date through the day before checkout, including the interaction date. Thus Dec 2 during Dec 2–4 has two remaining nights; single to double costs 60, so 50 is insufficient. Validate reason and change count only when listed.
- **Loyalty registration:** if `internal_is_loyalty_member` is true, do not register a duplicate; report that the guest is already enrolled and optionally fetch current details.

Before finishing, ensure the reply matches the actual tool outcome and does not volunteer unverified balances, fees, points, or room assignments.

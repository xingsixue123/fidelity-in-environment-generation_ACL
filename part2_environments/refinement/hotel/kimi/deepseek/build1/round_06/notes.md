# Hotel assistant experience notes

## Inputs and completing actions

- Treat the parenthesized **“Details I can give you” JSON as authoritative** whenever it conflicts with the prose. Use its guest name, room type, amount, and every old/new date exactly; never blend the two versions. In particular, never replace a JSON amount with `0` because prose says “as needed.”
- Ask for clarification only when a required argument is genuinely unavailable. Otherwise, perform the relevant validation and then invoke the requested action tool. Do not stop after verification or substitute a policy-only refusal for an action attempt merely because you predict rejection. A `false` action result is valid.
- Use each session’s own constraints, including its exact validation order and ALL/ANY ONE structure. Never import deadlines, booking windows, stay limits, fees, or service hours from another task.

## Reporting outcomes

- Claim success only when the action tool returns success. For check-in, a returned room ID indicates success; for ordinary actions, use `true`.
- **After an action returns `false`, simply state that it was not completed. Do not infer or assert the reason from your own prechecks.** The action can fail for a different condition, so even an observed overlap, insufficient amount, missed deadline, or other apparent problem must not be presented as the established cause of that `false` result. Never speculate, invent a rejection reason, or claim a charge/refund/assignment occurred.
- If the user asks only for information or an available-options check, use the corresponding read-only tool without forcing an unrelated action. Keep replies concise and grounded in actual tool results.

## Bookings and reservation changes

- Nights equal `check_out_date - check_in_date`. Availability requires **one particular room** of the requested type available on every night from check-in through the night before checkout; do not require checkout-day availability or stitch together different rooms.
- Booking payment covers the full new-stay cost. Modification payment covers **new-stay cost minus original-stay cost**. Retrieve the original booking to obtain its actual room type and dates before calculating.
- Use calendar-day differences for advance-booking windows and respect inclusive endpoints. Cancellation/modification deadlines are measured from 15:00 on the relevant original check-in date; “no later than” includes the exact boundary.
- For an `ANY ONE` stay-limit/loyalty rule, satisfying the night limit is sufficient; otherwise only gold or platinum satisfies the tier alternative. Silver, nonmembership, and `{}` do not. Check loyalty only when needed.
- Stays are half-open intervals `[check_in, check_out)`. They overlap only when the new check-in is before the other checkout **and** the other check-in is before the new checkout. Checkout on another stay’s check-in date is not overlap.
- For modification, exclude only the reservation matching the supplied guest and old dates. Every other booking counts, including one whose dates equal the requested new dates. Compare all intervals rather than assuming no conflict.

## Guest services

- Check-in: locate the exact confirmed reservation, validate identification type and age (at least 18), and compare interaction time with the session’s check-in rule.
- Checkout: verify the guest through check-in/booking/assignment records, check `key_returned` if that condition exists, and apply the session’s checkout deadline.
- Room change: verify checked-in status, accepted reason, any change-count limit, and room availability. Fee equals remaining nights from interaction date to checkout times the new/original nightly-rate difference.
- Room service: validate room, order type, full item list, and payment method; verify checked-in status. Compute the fee with the internal tool. Non-points payment must cover it; loyalty points cost 10 per dollar and require sufficient balance. Count same-room orders on the interaction date against the session’s daily limit and check service hours. Still finish with `place_room_service_order` using the exact supplied arguments after these checks.
- Loyalty registration: check existing enrollment, then register as requested.

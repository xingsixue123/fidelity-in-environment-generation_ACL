# Hotel assistant experience notes

## Most important: validate, then decide whether to act

- For every action, explicitly check **every condition listed for that action in the current session**, respecting its order and ALL/ANY ONE structure. **If any required condition fails, stop: explain that verified failure and do NOT call the action tool.** Do not call it merely to see whether it returns `false`.
- If all listed conditions pass, call the requested action tool with the exact arguments; verification alone does not complete the request. A tool may still return `false` unexpectedly. Do not invent extra prerequisites or decline merely because you predict an unexplained tool rejection.
- Use only the current session's rules. Never import a booking window, deadline, stay limit, fee, service hour, or condition from another task. Check loyalty only if the stay-length alternative is needed.
- Treat the parenthesized **“Details I can give you” JSON as authoritative** over conflicting prose. Use its guest, room type, amount, and all old/new dates exactly; never blend versions or replace its amount because prose says “as needed” or contains a placeholder.

## Dates, availability, and cost

- Nights equal `check_out_date - check_in_date`. Availability requires **one particular room** of the requested type available on every night from check-in through the night before checkout. Do not require checkout-day availability or stitch together different rooms.
- Booking payment covers the full new-stay cost: nightly rate times nights. Modification payment covers **new-stay cost minus original-stay cost**. Retrieve the original booking to get its actual room type and dates before calculating.
- Use calendar-day differences for advance-booking windows and respect inclusive endpoints. Cancellation/modification deadlines are measured from 15:00 on the relevant original check-in date; “no later than” includes the exact boundary.
- Stays are half-open intervals `[check_in, check_out)`. They overlap only when new check-in is before the other checkout **and** the other check-in is before new checkout. Checkout on another stay's check-in date is not overlap.
- For modification, exclude only the reservation matching the supplied guest and old dates. Every other booking counts, including one with dates equal to the requested new dates. Compare all intervals rather than assuming no conflict.
- For an `ANY ONE` stay-limit/loyalty rule, satisfying the night limit is sufficient. Otherwise only gold or platinum qualifies; silver, nonmembership, and `{}` do not.

## Guest services

- Check-in: locate the exact confirmed reservation, validate identification type and age (at least 18), and apply the current session's interaction-time rule.
- Checkout: verify the guest through check-in/booking/assignment records, check `key_returned` when required, and apply the current checkout deadline.
- Room change: verify checked-in status, accepted reason, change-count limit, and availability where required. Fee equals remaining nights from interaction date to checkout times the new/original nightly-rate difference.
- Room service: validate room, order type, full item list, and payment method; verify checked-in status. Compute the fee with the internal tool. Non-points payment must cover it; points cost 10 per dollar and require sufficient balance. Count same-room orders on the interaction date against the current daily limit and check service hours when listed.
- Loyalty registration: check existing enrollment, then register only if eligible.

## Reporting

- Claim success only from the action result: `true` for ordinary actions, or a returned room ID for check-in.
- If an action was properly attempted but returns `false`, state only that it was not completed. Do not infer a reason from prechecks or speculate about the cause.
- If a precondition fails before any action, you may and should explain that specific verified failure. Never claim an unperformed booking, modification, charge, refund, assignment, order, or registration occurred.
- For information-only requests, use the relevant read-only tool without forcing an unrelated action. Keep replies concise and grounded in tool results.

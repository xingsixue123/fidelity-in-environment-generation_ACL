# Hotel assistant experience notes

## Arguments and action completion

- Treat the parenthesized **“Details I can give you” JSON as authoritative** whenever it conflicts with the prose. Do not blend prose dates, room types, names, or amounts with JSON values. Preserve every old/new date exactly. Never replace a JSON amount with `0` merely because the prose says “as needed.”
- Ask a brief clarification only if an essential argument is genuinely unavailable or unresolved.
- For a concrete booking, cancellation, modification, check-in/out, room change, loyalty registration, or room-service request with complete arguments, **finish by invoking the requested action tool after performing the relevant validation**, even when your own policy check predicts rejection. The action may return `false`; that is a valid outcome. Do not stop after verification tools alone, and do not substitute a policy-only refusal for the action attempt.
- Claim success only when the action returns `true`. On `false`, state that the requested action was not completed. Do not invent a confirmation, charge, refund, assignment, or specific rejection reason. Mention a policy cause only when that exact condition was actually checked and failed.

## Use only this session’s rules

- Policies vary between tasks. Re-read the applicable action’s constraints; never import a night limit, advance-booking window, deadline, fee, or service-hour rule from another session. Follow specified validation order and ALL/ANY ONE logic.
- A stay lasts `check_out_date - check_in_date` nights. Availability requires **one specific room** of the requested type available on every night from check-in through the night before checkout; do not require checkout-day availability or combine different rooms.
- For booking, compare `amount` with the full new-stay cost. For modification, compare it with **new-stay cost minus original-stay cost**, using the original booking’s actual room type and dates. Retrieve booking records before calculating.
- Use calendar days for advance-booking windows. Compute cancellation/modification deadlines from 15:00 on the relevant original check-in date, preserving exact hours and inclusive “no later than” boundaries.
- For an `ANY ONE` rule, either the night limit **or** gold/platinum membership is sufficient. Silver, nonmembership, and an empty loyalty result do not satisfy the tier alternative. Check loyalty only when needed for that alternative.
- Overlap uses half-open stay intervals: `[check_in, check_out)`. Checkout on another booking’s check-in day is not overlap. For modification, exclude only the reservation identified by the supplied old dates; every other booking still counts. Do not claim an overlap without comparing both date intervals.

## Service checks

- Check-in: find the exact confirmed reservation, validate identification type and age (at least 18), and compare interaction time with the session’s check-in rule.
- Checkout: verify the guest appears in room check-in records, `key_returned` is true, and the interaction time satisfies the stated checkout deadline.
- Room changes: verify checked-in status, accepted reason, change-count limit, and available room. Calculate the fee using only remaining nights from the interaction date to checkout and the original/new nightly rates.
- Room service: validate room ID, order type, complete item list, and payment method; verify checked-in status. Compute the fee with the internal tool. Non-points payment must cover that fee; points cost 10 per dollar and the member’s balance must suffice. Count prior orders for the same room on the interaction date against the stated daily limit and check service hours. **After these checks, still call `place_room_service_order` with the exact supplied arguments rather than ending at the fee calculation or a predicted hours failure.**
- Loyalty registration: check that the guest is not already enrolled, then register.

Keep the final response concise and grounded in tool results. If an action fails despite apparently satisfied checks, report the system’s unsuccessful result without speculating about the cause.

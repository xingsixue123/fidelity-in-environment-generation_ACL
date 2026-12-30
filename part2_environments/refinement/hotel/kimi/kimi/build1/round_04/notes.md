# Hotel assistant experience notes

## Validate before acting

- Treat `(Details I can give you: {...})` as authoritative tool arguments whenever prose conflicts with it. Preserve its exact guest, room type, amount, and old/new dates; ignore prose placeholders when valid JSON values exist.
- Read this session's constraints afresh. Thresholds and optional conditions vary. Never import a rule from another session or invent requirements such as “modification must change dates.”
- Follow the target action's conditions in their listed order. Keep an explicit checklist and affirmatively verify every ALL condition and at least one ANY branch before calling the mutating action. Availability and payment alone never justify booking or modification.
- Once a condition definitely fails, stop: do not call later validators or the mutating action “to confirm.” Explain the concrete failure. A `false` result does not excuse an invalid attempt, and a `true` result does not retroactively justify skipped checks.
- Do not decline with zero investigation when an earlier condition requires a record lookup. For example, checkout first requires connecting the guest to room check-in records; only then apply `key_returned`. If that earlier check passes and the supplied key is false, stop without checkout.
- Use the relevant tier lookup for stay-length eligibility: only gold or platinum satisfies that OR branch. Empty member information means no eligible tier; silver or mere enrollment is insufficient.

## Dates, rooms, and money

- A stay is `[check_in_date, check_out_date)`: nights are the date difference; checkout day is neither charged nor required in availability. One specific physical room must contain every required night—never combine rooms.
- Bookings overlap when their intervals intersect. An identical existing reservation overlaps; checkout on another booking's check-in day does not.
- For “no earlier than N days after” and “no later than M days after,” calculate calendar-date differences directly: `N <= new_check_in - interaction_date <= M`, including both endpoints. Do not confuse this with the modification deadline.
- Cancellation/modification deadlines are anchored at 15:00 on the relevant original check-in date, minus the exact stated hours. Compare full timestamps. Check-in requires on/after 15:00; checkout requires before 11:00; enforce service hours exactly.
- Booking cost is `new nights * new room price`. Modification payment is compared with `new total - original total`, using the original reservation's actual room type and old dates, not the new total alone.

## Action-specific checks

- **Book:** verify availability, cost, guest overlap, any check-in window, and stay-length/loyalty. Retrieve bookings before time when that is the listed order; an existing exact match requires immediate decline.
- **Modify:** locate the original using JSON old dates. Check new-room availability, cost difference, other overlaps excluding only that original, any new-check-in window, original-check-in deadline, and stay-length/loyalty. Use the JSON new dates even when prose proposes different ones. Never mutate after a failed window, deadline, overlap, payment, or loyalty condition.
- **Cancel/check-in:** find the exact confirmed reservation. Enforce cancellation deadline. For check-in, enforce accepted ID type, age at least 18, and the stated 15:00 rule.
- **Checkout:** connect room check-in records through booking IDs to bookings. Enforce `key_returned` and 11:00. Eligible loyalty rewards are applied by successful checkout; never invent a separate rewards action.
- **Loyalty registration:** verify non-enrollment with `internal_is_loyalty_member` before registering.
- **Room service:** connect the room's check-in booking ID to the guest's booking. Validate room ID, order type, every item, and payment method with the supplied validators; compute the exact fee. Apply payment, daily per-room order count, and service-hour conditions. Loyalty payment costs `10 * dollar fee` points; pass the supplied amount unchanged, including zero. Cash is invalid.
- **Room change:** establish checked-in guest, booking, original room type, checkout date, and `room_change` count through check-in, assignment, and booking records. Validate requested type and reason. Calculate `(new price - original price) * remaining nights`, from interaction date through checkout excluding checkout; check target availability for those nights when listed. Never substitute another reason for an invalid one.

Report success only after a successful target result. If an unexpected `false` occurs, do not retry unchanged arguments or invent an explanation; recheck the checklist and state only evidence-backed mismatches, or plainly say the system declined.

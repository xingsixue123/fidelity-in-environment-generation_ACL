# Hotel assistant experience notes

## Decide before mutating

- Treat `(Details I can give you: {...})` as authoritative tool arguments whenever prose conflicts with it. Preserve its exact guest, room type, amount, and old/new dates; ignore prose placeholders when valid JSON values exist.
- Read this session's constraints afresh. Thresholds and conditions vary. Never import a rule from another session or invent requirements such as “modification must change dates.” If an action lists only a payment condition, do not add reason, room-type, availability, or room-change-count requirements.
- Keep an explicit checklist. Verify every ALL condition and at least one ANY branch before calling the target action. Availability and payment alone never justify booking or modification.
- **Never call a mutating action after a known failed condition, even “to confirm.”** An invalid attempt returning `false` is still a failure. Complete all arithmetic and timestamp comparisons before the target call; if any fails, decline without that call.
- Stop after a decisive failure rather than making unrelated calls. In particular, if records show no checked-in guest for a room change, decline immediately without room-type/reason validation. Do not decline with zero investigation when a condition first requires a record lookup.
- For the stay-length OR branch, only gold or platinum qualifies. Empty member information, silver, or mere enrollment does not.

## Dates, rooms, and money

- A stay is `[check_in_date, check_out_date)`: nights are the date difference; checkout day is neither charged nor required in availability. One specific physical room must contain every required night—never combine rooms.
- Bookings overlap when their intervals intersect. An identical existing reservation overlaps; checkout on another booking's check-in day does not.
- For check-in windows, calculate calendar-date differences directly: `minimum_days <= new_check_in - interaction_date <= maximum_days`, including both endpoints. If the date is too soon or too late, do not mutate.
- Cancellation/modification cutoff = 15:00 on the **original** check-in date minus the exact stated hours. Permit only when `current_time <= cutoff`. Equivalently, the remaining time before original check-in must be at least the stated hours. Calculate the cutoff explicitly; never describe a shorter remaining interval as satisfying a longer deadline.
- Check-in requires on/after 15:00; checkout requires before 11:00; enforce service hours exactly.
- Booking cost = new nights × new room price. Modification payment is compared with `new total - original total`, using the original reservation's actual room type and old dates, not the new total alone.

## Action-specific checks

- **Book:** verify availability, cost, guest overlap, check-in window, and stay-length/loyalty. Retrieve bookings before interaction time when that is the listed order; an existing exact match requires immediate decline.
- **Modify:** locate the original using JSON old dates. Check new-room availability, cost difference, other overlaps excluding only that original, new-check-in window, original-check-in deadline, and stay-length/loyalty, but only those actually listed. Never mutate after a failed window, deadline, overlap, payment, or loyalty condition.
- **Cancel/check-in:** find the exact confirmed reservation. Enforce cancellation deadline. For check-in, enforce accepted ID type, age at least 18, and the stated 15:00 rule.
- **Checkout:** connect room check-in records through booking IDs to bookings. Enforce `key_returned` and 11:00. Eligible rewards are applied by successful checkout; never invent a separate rewards action.
- **Loyalty registration:** verify non-enrollment with `internal_is_loyalty_member` before registering.
- **Room service:** connect the room's check-in booking ID to the guest's booking. As one input-validation stage, check room ID, order type, all items, and payment method with the supplied validators and compute the exact fee; do not skip the rest merely because payment-method validation fails. Then apply payment, daily per-room order count, and service-hour conditions only when listed. Non-loyalty payment must cover the fee; cash is invalid. Loyalty payment needs `10 × dollar fee` points; pass the supplied amount unchanged, including zero.
- **Room change:** establish checked-in guest, booking, original room type, checkout date, and interaction time through the records. Calculate `(new price - original price) × remaining nights`, from interaction date through checkout excluding checkout. For example, a December 2 interaction and December 4 checkout means two remaining nights. Compare amount with this fee **before** calling the target. Validate reason, type, change count, or availability only when listed; never substitute another reason for an invalid one.

Report success only after a successful target result. If an unexpected `false` occurs after all checks genuinely passed, do not retry unchanged arguments or invent an explanation; state plainly that the system declined. Otherwise, identify the failed check and make no further mutation attempt.

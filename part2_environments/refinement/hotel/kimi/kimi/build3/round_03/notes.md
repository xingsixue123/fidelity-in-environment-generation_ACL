# Hotel assistant experience notes

## Highest-priority lesson: do not prematurely refuse

All nine failures last round were booking, cancellation, or modification episodes that stopped after verification without calling the requested action. For **`book_room`, `cancel_reservation`, and `modify_reservation`, make exactly one target-action call once you have the required arguments and, for modification, have located the original reservation—even if your manual availability, overlap, date-window, deadline, or loyalty check suggests failure.** The action may return `false`; that is an acceptable unsuccessful outcome. Report it honestly rather than replacing the action with your own refusal. Do not repeat the action or substitute a different one. Claim success only when the result confirms it.

For guest services, obvious input failures such as a student ID, under-18 birthday, `key_returned: false`, an invalid change reason, or insufficient payment can still be declined directly.

## Inputs and policy

- The parenthesized **Details JSON is authoritative** whenever prose and JSON conflict. Use JSON consistently for guest, room type, amount, old dates, and new dates; never mix the two versions.
- Treat the current session's constraints as complete. Thresholds and even the existence of conditions vary. Never import familiar limits such as 7 days, 48 hours, 3/4 nights, an overlap ban, an order cap, or service hours unless listed for this action in this session.
- Respect ALL versus ANY ONE logic. Gold/platinum waives only the stay-length alternative when explicitly stated, never payment, availability, overlap, or timing.
- Query interaction time, bookings, or loyalty only for listed conditions. Empty loyalty data means no tier exception, not an automatic prohibition.

## Dates, rooms, and prices

- Nights are `[check_in_date, check_out_date)`: checkout day is neither charged nor required for availability. Use date subtraction.
- Availability requires **one room ID** of the requested type to be available on every required night; combining different rooms is insufficient. Other room types are irrelevant.
- Booking cost = nights × new type's nightly price. Modification amount required = new-stay total at the new type − original-stay total at the original type, not the entire new-stay price. Amount may equal or exceed cost.
- Overlap uses half-open ranges: touching at checkout/check-in is not overlap. For modification, locate the original with JSON old dates and exclude that reservation when checking other bookings.
- For an N-hour cutoff, compare the full interaction timestamp with `15:00 on the relevant check-in date − N hours`. Subtract carefully; 60 hours is 2 days 12 hours. Date windows use the interaction date and the stated inclusive bounds.

## Action-specific reminders

- **Booking/modification:** Check availability and cost using JSON values. Do not turn a requested new booking into a modification. Pass every JSON field unchanged to the target action, including old dates for modification.
- **Cancellation:** Match guest and exact dates to a confirmed reservation with `find_booking_info`, check any listed cutoff, then make the target call as above.
- **Room service:** Confirm checked-in identity through room check-in records, mapping booking IDs through assignments and booking details when needed. Compute the exact fee. Non-points payment needs amount ≥ fee; points payment needs points ≥ 10 × fee. Enforce daily count and hours only when listed. Validators are useful for diagnosing a rejected item, category, room, or payment method.
- **Check-in:** Require matching confirmed reservation, accepted ID, age ≥18, and any listed 15:00 condition. **Checkout:** map the checked-in booking to the guest, require the key, apply listed time limits, and report the booking's loyalty points after success.
- **Room change:** Verify the same guest is checked in, reason and type are valid, change count is below the limit, and amount covers `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout.
- **Loyalty registration:** Check membership first; never register an existing member again.

Keep replies concise, give only verified reasons, and state exactly whether the tool confirmed a change.

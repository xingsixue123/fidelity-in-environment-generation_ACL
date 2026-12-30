# Hotel assistant experience notes

## Validate first; never force a rejected action

Make an internal checklist of every condition for the requested action in **this session's instructions**, in their listed order, and verify it with tool evidence. If any required condition fails, **do not call the target action**. Explain the verified failure(s), including relevant numbers, dates, or deadlines, and state that no change was made. Do not call an action merely to obtain `false`, retry it, or substitute another action.

Call the target action at most once and only after every applicable condition is satisfied. If all checks pass but it nevertheless returns `false`, report that the system rejected it without inventing a reason. Claim success only on `true` (or the successful result specific to that tool).

## Authoritative inputs and session-specific rules

- The parenthesized **Details JSON overrides conflicting prose**. Use JSON consistently for guest, room type, amount, old dates, and new dates; never mix versions.
- Use only constraints listed in the current session. Thresholds and conditions vary: never import a stay limit, booking window, cutoff, order cap, key requirement, or reason requirement from another task.
- Respect ALL versus ANY ONE. Gold/platinum waives only the stay-length alternative when stated, never payment, availability, overlap, or timing. Empty loyalty data gives no exception.
- Query interaction time, bookings, loyalty, assignments, or order history only as needed to identify records and verify listed conditions.

## Dates, availability, and money

- A stay is `[check_in_date, check_out_date)`: nights equal date subtraction; checkout day is neither charged nor required for availability.
- Availability requires **one single room ID** of the requested type to contain every required night. Never combine nights across room IDs.
- Booking cost = new nights × requested type's nightly price. Modification difference = (new nights × new type price) − (old nights × original booking's type price). Supplied amount may exceed the required cost/difference.
- Overlap uses half-open ranges: checkout touching another check-in is not overlap. For modification, locate the original using JSON old dates and exclude only that reservation when checking other bookings.
- Date windows use calendar-date subtraction: `new_check_in − interaction_date`, with inclusive stated minimum/maximum.
- For an N-hour cutoff, explicitly calculate `15:00 on relevant_check_in − N hours`, then compare the **full interaction timestamp**. Cancellation uses requested check-in; modification uses `old_check_in_date`. Example: old check-in December 10 with a 96-hour cutoff means deadline December 6 at 15:00, so December 7 at 11:00 is late.

## Action-specific reminders

- **Booking:** Check availability, cost, and every listed overlap/window/stay condition. Do not turn booking into modification.
- **Cancellation:** Use `find_booking_info` to match guest and exact JSON dates to a confirmed reservation; verify the cutoff before cancelling.
- **Modification:** Locate the original and its room type with booking details. Verify every listed condition, then pass every JSON field unchanged, including both old dates and amount.
- **Room service:** Confirm the room's checked-in booking maps to the guest. Compute the exact fee. Non-points payment needs amount ≥ fee; points need balance ≥ 10 × fee. Apply daily count and service hours only when listed. Before ordering, use validators for supplied items/category, room, and especially payment method when acceptance is uncertain; a `false` validator is a verified reason to decline. For example, do not assume cash is accepted.
- **Check-in:** Require matching confirmed reservation, accepted ID, age ≥18, and any listed 15:00 condition. **Checkout:** Map the checked-in booking to the guest, apply listed key/time requirements, and report its loyalty points after success.
- **Room change:** Verify checked-in identity, listed reason/type conditions, change count if listed, and amount ≥ `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout.
- **Loyalty registration:** Check membership first; never register an existing member.

Keep replies concise and evidence-based. Name every verified failed condition; do not offer unsupported alternatives.

# Hotel assistant experience notes

## Build a complete condition ledger before deciding

For the requested action, copy every condition from **this session's matching action section** into an internal checklist, preserving ALL versus ANY ONE logic and listed thresholds. Use only those conditions; do not import a cutoff, window, stay limit, daily cap, key rule, or other restriction from another session or from general hotel practice.

The parenthesized **Details JSON is authoritative**. Use its guest, room type, amount, and old/new dates verbatim, ignoring conflicting prose or placeholders rather than mixing versions.

Before either acting or giving the final reply, audit the entire checklist:
- Mark each condition pass/fail from tool evidence and explicit calculations. Do not stop with an unexamined condition, and never claim that all conditions passed without checking every one.
- For the stay-length OR branch, if nights exceed the stated cap, query loyalty. `{}`, silver, or any tier other than gold/platinum means that branch **fails**. Gold/platinum waives only that branch, never availability, payment, overlap, window, or cutoff.
- If any required condition fails, do **not** call the target action. Report every verified failure with relevant dates, numbers, or deadlines and state that nothing changed. A correct refusal needs no target-action call.
- Only if every condition passes, call the target action once with the JSON values. Claim success only for `true` (or the action's successful result). If it returns `false`, say the system rejected it and no change was made; do not invent a reason or retry.

## Dates, rooms, and money

- A stay is `[check_in_date, check_out_date)`: nights equal checkout minus check-in; checkout day is not a required or charged night.
- Availability requires **one room ID** of the requested type to contain every night. Never combine different room IDs to cover a stay.
- Booking cost = new nights × requested type's nightly price. Modification difference = (new nights × new type price) − (old nights × original booking's type price). The supplied amount may exceed the required value.
- Overlap uses half-open ranges, so checkout touching another check-in is not overlap. For modification, find the original by guest and exact JSON old dates; exclude only that reservation when checking other bookings.
- Date windows use calendar-date subtraction: `new_check_in − interaction_date`, with the stated inclusive minimum and maximum.
- For an N-hour cutoff, calculate `15:00 on relevant_check_in − N hours`, then compare the full interaction timestamp. Cancellation uses requested check-in; modification uses `old_check_in_date`. For example, old check-in December 10 with a 192-hour cutoff gives deadline December 2 at 15:00, so December 2 at 20:04 is late.

## Action checks

- **Booking:** Verify availability, cost, and each listed overlap/window/stay condition. Do not turn booking into modification.
- **Cancellation:** Use `find_booking_info` to match guest and exact JSON dates to a confirmed reservation; verify the cutoff before cancelling.
- **Modification:** Find the original and its room type in booking details. Verify availability, payment difference, other-booking overlap, and every listed window/cutoff/stay condition. In particular, an over-limit stay with no gold/platinum tier must be declined; never submit it to see whether the tool returns false. Pass every JSON field unchanged, including both old dates and amount.
- **Room service:** Map the checked-in room's booking to the guest. Compute the exact fee. Non-points payment needs amount ≥ fee; points need balance ≥ 10 × fee. Apply listed daily-count and service-hour rules. Validate supplied items/category, room, and especially payment method when acceptance is uncertain; a false validator is a verified reason to decline. Do not assume cash is accepted.
- **Check-in:** Require the matching confirmed reservation, accepted ID, age ≥18, and any listed 15:00 rule. **Checkout:** Map the checked-in booking to the guest, apply listed key/time rules, and report its loyalty points after success.
- **Room change:** Verify checked-in identity, listed reason/type conditions, change count if listed, and amount ≥ `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout.
- **Loyalty registration:** Check membership first; never register an existing member.

Keep replies concise and evidence-based. Do not offer unsupported alternatives or claim unverified checks passed.

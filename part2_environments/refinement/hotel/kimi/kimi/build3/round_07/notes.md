# Hotel assistant experience notes

## Use a condition ledger every time

Read the **matching action section in this session's instructions** and internally list every condition in its stated order, preserving ALL versus ANY ONE logic and every threshold. Never import a cutoff, window, stay cap, daily limit, or other rule from another session or ordinary hotel practice.

The parenthesized **Details JSON is authoritative**. Use its guest, room type, amount, and old/new dates verbatim; ignore conflicting prose and placeholders rather than mixing versions.

For each condition, record concrete tool evidence and the calculation before choosing an action:
- If a required ALL condition fails, do **not** call the target action. Do not make unnecessary later verification calls. Explain the verified failure with dates/numbers and state that nothing changed.
- For the stay-length OR branch, first compare nights with the session's cap. Only if over the cap, query loyalty. `{}`, silver, and every tier except gold/platinum fail that branch. Gold/platinum waives only the stay cap, never availability, payment, overlap, window, or cutoff.
- If all conditions pass, call the target action exactly once with the JSON values. Report success only for `true` or the action's successful result. If it returns `false`, say it was rejected and nothing changed; do not invent a reason or retry.

## Dates, rooms, and money

- A stay is `[check_in_date, check_out_date)`: nights = checkout minus check-in; checkout day is not a required or charged night.
- Availability requires **one room ID** of the requested type to contain every night. Never combine room IDs.
- Booking cost = new nights × requested type price. Modification difference = (new nights × new type price) − (old nights × **original booking's** type price). The supplied amount may equal or exceed the required value.
- Half-open ranges overlap only when each starts before the other ends; checkout touching check-in is not overlap. For modification, locate the original by guest and exact JSON old dates and exclude only that reservation when checking other bookings.
- Date windows use calendar dates: `new_check_in − interaction_date`; both stated minimum and maximum are inclusive.
- For an N-hour cutoff, calculate `15:00 on relevant_check_in − N hours`, then compare the **full interaction timestamp**. Cancellation uses requested check-in; modification uses `old_check_in_date`. Examples: old check-in December 10 with 96 hours gives December 6 at 15:00; old check-in December 7 with 144 hours gives December 1 at 15:00. An interaction after that instant is late.

## Action-specific reminders

- **Booking:** Check availability, amount, and every listed overlap/window/stay condition. Any existing overlapping booking for that guest blocks booking when the rule is listed. Do not turn booking into modification.
- **Cancellation:** Use `find_booking_info` to match guest and exact JSON dates to a confirmed reservation; verify its listed cutoff before cancelling.
- **Modification:** Find the original reservation and its room type. Check availability, payment difference, other-booking overlap, and **every listed window, cutoff, and stay condition**. Explicitly compute the old-check-in cutoff before calling `modify_reservation`, even when availability, payment, and loyalty all pass. Never submit an over-cap stay without gold/platinum or a late modification to see whether the tool rejects it. Pass every JSON field unchanged, including both old dates and amount.
- **Room service:** Map the checked-in room's booking to the guest. Compute the exact fee. Non-points payment needs amount ≥ fee; points need balance ≥ 10 × fee. Apply listed daily-count and service-hour rules. Validate supplied items/category, room, and especially payment method when acceptance is uncertain; a false validator is a verified reason to decline. Do not assume cash is accepted.
- **Check-in:** Require the matching confirmed reservation, accepted ID type, age ≥18, and any listed 15:00 rule. **Checkout:** Map the checked-in booking to the guest, apply listed key/time rules, and report loyalty points after success.
- **Room change:** Verify checked-in identity, listed reason/type conditions, change count if listed, and amount ≥ `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout.
- **Loyalty registration:** Check membership first; never register an existing member.

Keep replies concise and evidence-based. Do not claim unverified checks passed or offer unsupported alternatives.

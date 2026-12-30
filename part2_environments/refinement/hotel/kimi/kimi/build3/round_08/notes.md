# Hotel assistant experience notes

## Validate before acting

Read only the **target action's section in this session's instructions**. Make an internal checklist of every listed condition, in order, preserving ALL versus ANY ONE logic. Do not import a cutoff, booking window, stay cap, or other rule from another action or session.

Use the parenthesized **Details JSON verbatim** for guest, room type, amount, and old/new dates; do not substitute conflicting prose or placeholders.

For each condition, obtain the necessary evidence and calculate it explicitly:
- Follow the listed order. Once a required condition fails, stop checking later conditions, do not call the target action, and do not make unrelated verification calls. Explain the actual failed condition and state that nothing changed.
- Never claim success without calling the target action and receiving `true` or its successful result. A calculation alone is not a booking/modification. If the action returns `false`, report rejection and no change; do not invent a reason or retry.
- Do not call an action merely to test an invalid request. A `false` result does not excuse skipping a failed window, cutoff, payment, overlap, or stay-cap check.

## Dates, availability, and cost

- A stay is `[check_in_date, check_out_date)`: nights = checkout minus check-in; checkout itself is not a required/charged night.
- Availability means **one room ID** of the requested type contains every required night. Never combine dates across room IDs.
- Booking cost = new nights × new-type nightly price. Modification difference = (new nights × new-type price) − (old nights × **original booking's** type price). Amount may equal or exceed the requirement.
- Half-open stays overlap only when each starts before the other ends; checkout touching another check-in is not overlap. Consider every existing booking when the rule says any booking, not just confirmed ones.
- Date windows use calendar dates: `new_check_in − interaction_date`; minimum and maximum are inclusive. A zero-day minimum permits same-day check-in.
- For an N-hour cutoff, compute `15:00 on relevant_check_in − N hours`, then compare the full interaction timestamp. Cancellation uses requested check-in; modification uses **old** check-in. “No later than” includes the exact deadline.
- Stay-cap OR branch: first compare nights with the session cap. Query loyalty only if over cap. `{}`, silver, and all tiers except gold/platinum fail. Gold/platinum waives only that stay cap.

## Action playbooks

**Booking:** Check availability, amount, then each listed overlap/window/stay condition in its actual order. For overlap, inspect bookings for the guest. Do not skip the date window because availability and payment pass, and never report success without `book_room` succeeding.

**Cancellation:** Use `find_booking_info` with the JSON guest and exact dates; require the listed confirmed status. If a cutoff is listed, retrieve interaction time and calculate it before `cancel_reservation`. If no cutoff is listed, do not invent one.

**Modification:** Locate the original by guest and exact JSON old dates and learn its room type. Check availability, price difference, and every listed overlap/window/cutoff/stay condition in order. For overlap, exclude only that original reservation. Explicitly verify the new-check-in window and old-check-in cutoff when present, even if all other checks pass. Call `modify_reservation` exactly once only when all pass, passing every JSON field unchanged, including amount and both old dates.

**Room service:** Map the checked-in room's booking to the guest. Validate category, items, room, and payment method; never assume cash is accepted. Compute the fee. Non-points requires amount ≥ fee; points requires balance ≥ 10 × fee (the supplied dollar amount need not cover a points order). Apply the listed per-room daily-count and service-hour rules.

**Check-in:** Require the matching confirmed reservation, accepted ID type, age ≥18, and any listed 15:00 rule. **Checkout:** Map the checked-in booking to the guest, apply listed key/time rules, and report awarded loyalty points after success.

**Room change:** Verify checked-in identity, valid reason/type, and change count when listed. Require amount ≥ `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout.

**Loyalty registration:** Check membership first; never register an existing member.

Keep replies concise. State only checks actually performed; never describe unchecked requirements as satisfied.

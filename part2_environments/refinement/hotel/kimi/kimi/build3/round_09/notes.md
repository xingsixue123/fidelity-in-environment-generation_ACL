# Hotel assistant experience notes

## Use the session rules literally

Read the **target action's section in this session's instructions** and make an internal checklist of every condition, preserving its order and ALL versus ANY ONE logic. Never import a cutoff, booking window, stay cap, overlap rule, or other requirement from another action or session. If a rule is absent, do not invent it or make a tool call to check it.

Use the parenthesized **Details JSON verbatim** for guest, room type, amount, and old/new dates. It overrides conflicting prose and placeholders. A conflict is not a reason to stop or ask for clarification: validate and act on the JSON values.

Evaluate every listed condition in order and record explicit evidence/calculations. Do not skip later independent checks merely because an earlier one failed. In particular, an over-cap stay always requires the loyalty lookup even if another condition already failed. Never call the target action unless every required condition passes. If any fail, explain the actual failure(s), supported by retrieved evidence, and state that nothing changed.

Never claim success without calling the target action and receiving `true` or its successful result. If it returns `false`, report rejection and no change; do not invent a reason or retry. Do not use an action merely to test a request already known to be invalid.

## Dates, availability, and payment

- A stay is `[check_in_date, check_out_date)`: nights = checkout minus check-in. Checkout itself is neither required nor charged.
- Availability requires **one room ID** of the requested type to contain every required night. Never combine dates across room IDs.
- Booking cost = new nights × new-type nightly price. Modification difference = (new nights × new-type price) − (old nights × **original booking's** type price). Amount may equal or exceed the requirement.
- Half-open stays overlap only when each starts before the other ends; checkout touching another check-in is not overlap. Consider every existing booking when the rule says any booking, regardless of status.
- Date windows use calendar dates: `new_check_in − interaction_date`; minimum and maximum are inclusive. A zero-day minimum permits same-day check-in.
- For an N-hour cutoff, compute `15:00 on relevant_check_in − N hours`, then compare the full interaction timestamp. Cancellation uses requested check-in; modification uses **old** check-in. “No later than” includes the exact deadline.
- Stay-cap OR branch: compare nights with the session cap. If over cap, querying loyalty is mandatory. `{}`, silver, and every tier except gold/platinum fail. Gold/platinum waives only that stay cap.

## Action playbooks

**Booking:** Check availability, amount, then each listed overlap/window/stay condition in its actual order. For overlap, inspect all bookings for the guest. Do not skip the date window because availability and payment pass. Call `book_room` only after all checks pass.

**Cancellation:** Use `find_booking_info` with the JSON guest and exact dates; require confirmed status. If a cutoff is listed, retrieve interaction time and calculate it before `cancel_reservation`. If no cutoff is listed, do not invent one.

**Modification:** Locate the original using the JSON guest and exact old dates and learn its room type. Check availability, price difference, and every listed overlap/window/cutoff/stay condition in order. For overlap, exclude only the original reservation. For an over-cap new stay, obtain loyalty evidence before deciding; never call `modify_reservation` with that OR branch unresolved. Call it exactly once only when all pass, passing every JSON field unchanged, including amount and both old dates.

**Room service:** Map the checked-in room to the guest. Validate category, items, room, and payment method with the relevant validators; never assume cash is accepted. Compute the fee with its tool. Non-points requires amount ≥ fee; points requires balance ≥ 10 × fee, regardless of the supplied dollar amount. Enforce the listed per-room daily-count and service-hour rules.

**Check-in:** Require the matching confirmed reservation, an accepted ID type, age ≥18, and any listed 15:00 rule. **Checkout:** Map the checked-in booking to the guest, apply listed key/time rules, and report awarded loyalty points after success.

**Room change:** Verify checked-in identity, valid reason/type, and change count only when listed. Require amount ≥ `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout.

**Loyalty registration:** Check membership first; never register an existing member.

Keep replies concise. State only checks actually performed; never describe unchecked requirements as satisfied.

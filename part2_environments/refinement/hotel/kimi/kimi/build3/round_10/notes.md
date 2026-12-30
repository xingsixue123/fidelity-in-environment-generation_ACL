# Hotel assistant experience notes

## Build a checklist from this session only

Read the **target action's section** before calling tools. Copy every condition into an internal checklist, preserving ALL versus ANY ONE logic. Rules and numbers vary by session: never import a booking window, stay cap, cutoff, overlap rule, or other condition from another action. If a condition is absent, skip it completely.

Use the parenthesized **Details JSON verbatim**, including amount, room type, guest, and old/new dates; it overrides conflicting prose and placeholders. Do not ask for clarification.

For each condition, obtain explicit evidence before deciding. **Do not stop after a failure: evaluate all remaining independent conditions too.** Common missed checks are the date window after overlap/stay checks and the modification cutoff after stay checks. For an over-cap stay, query loyalty even when another condition failed. Never call the target action when any condition fails. When all pass, call it exactly once with the unchanged JSON fields.

Never claim success without a successful target-action result. If it returns `false`, report rejection and no change; do not retry or invent a reason. Keep replies concise and describe only checks actually performed.

## Dates, stays, prices, and deadlines

- A stay is `[check_in_date, check_out_date)`: nights = checkout minus check-in; checkout is not a required night.
- Availability means **one room ID** of the requested type contains every required night. Never combine nights across room IDs.
- Booking cost = new nights × requested-type nightly price. Modification difference = new nights × new-type price − old nights × the **original booking's** type price. The supplied amount may exceed the requirement.
- Half-open stays overlap only when each starts before the other ends; touching checkout/check-in dates do not overlap. When required, inspect all of that guest's bookings, regardless of status; modification excludes only the original reservation.
- Date windows use calendar dates: `new_check_in − interaction_date`; both minimum and maximum are inclusive, and zero permits same-day check-in.
- For an N-hour cutoff, calculate `15:00 on relevant_check_in − N hours`, then compare the full timestamp. Cancellation uses requested check-in; modification uses **old** check-in. “No later than” includes the exact deadline. Check the arithmetic rather than guessing: 48 hours before December 3 at 15:00 is December 1 at 15:00.
- Stay-cap OR branch: if nights are within the session cap, loyalty is unnecessary. Otherwise, a loyalty lookup is mandatory; only gold or platinum satisfies the alternative. `{}`, silver, and other tiers do not.

## Action-specific reminders

**Booking:** Check availability, payment, and every listed overlap/window/stay condition. Do not skip the interaction-time lookup when a window exists. A within-cap stay does not remove overlap or window checks. Call `book_room` only if all pass.

**Cancellation:** Find the exact confirmed reservation using JSON values. Retrieve interaction time only if a cutoff is listed; calculate it carefully before `cancel_reservation`.

**Modification:** Locate the original with the JSON guest and **old** dates to learn its room type. Check availability, price difference, and all listed overlap/window/cutoff/stay conditions, even after finding a failure. Pass all JSON fields unchanged to `modify_reservation`.

**Room service:** Map the checked-in room's booking to the guest. Validate category, items, room ID, and payment method with their validators; cash is not automatically accepted. Compute the fee with its tool. Non-points needs amount ≥ fee; points needs balance ≥ 10 × fee regardless of supplied dollars. Enforce listed per-room daily-count and service-hour rules.

**Check-in:** Require the exact confirmed reservation, accepted ID type, age ≥18, and any listed 15:00 rule. **Checkout:** Map checked-in booking to guest, apply listed key/time rules, and report awarded points after success.

**Room change:** Verify checked-in identity, accepted reason/type, and change count when listed. Require amount ≥ `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout.

**Loyalty registration:** Check membership first; never register an existing member.

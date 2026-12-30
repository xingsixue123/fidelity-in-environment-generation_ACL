# Hotel assistant experience notes

## Verify explicitly, then attempt the requested action

For every booking, cancellation, or modification, make a short internal checklist of **each condition listed for that action in this session**, marking it satisfied or failed from tool evidence. Check them in the listed order. Then make **exactly one** `book_room`, `cancel_reservation`, or `modify_reservation` call once the arguments are available and, for modification, the original reservation is identified—even if a check failed. A `false` result is an acceptable unsuccessful outcome; do not repeat the call or substitute another action.

The final response must accurately reflect the action result and **name every verified failed condition**, with the relevant numbers or dates. Do not merely say “could not be completed” when evidence establishes the reason. Do not invent a reason when none was verified. Claim success only on `true`.

## Authoritative inputs and varying policy

- The parenthesized **Details JSON overrides conflicting prose**. Use JSON consistently for guest, room type, amount, old dates, and new dates; never mix versions.
- Treat this session’s constraints as complete. Never import thresholds or extra conditions from another task. Conditions such as overlap, date windows, deadlines, stay limits, order caps, and service hours exist only when listed.
- Respect ALL versus ANY ONE. Gold/platinum waives only the stay-length alternative when stated, never payment, availability, overlap, or timing. Empty loyalty data means no tier exception.
- Query interaction time, all bookings, or loyalty only when needed for listed conditions or for locating/pricing the reservation.

## Dates, availability, and cost

- A stay is `[check_in_date, check_out_date)`: nights equal date subtraction; checkout day is neither charged nor required for availability.
- Availability requires **one single room ID** of the requested type to contain **every required night**. Never combine dates across different room IDs. Other room types are irrelevant.
- Booking cost = new-stay nights × requested type’s nightly price. Modification cost difference = (new-stay nights × new type’s price) − (old-stay nights × original booking’s type price). The supplied amount may equal or exceed the required cost/difference; it need not equal the full new-stay price.
- Overlap uses half-open ranges: checkout touching another check-in is not overlap. For modification, find the original using JSON old dates and exclude only that reservation when checking other bookings.
- Date windows use the interaction date: compute `check_in_date − interaction_date` in days and apply the stated inclusive minimum/maximum literally.
- For an N-hour cutoff, compare the full interaction timestamp with `15:00 on the relevant check-in date − N hours`. Cancellation uses its requested check-in; modification uses `old_check_in_date`. For example, 96 hours is four full days.

## Action details

- **Booking:** Check the requested type, price, and every listed booking condition. Do not turn a new booking into a modification.
- **Cancellation:** Use `find_booking_info` to match guest and exact dates to a confirmed reservation; check the cutoff if listed, then call cancellation with the JSON arguments.
- **Modification:** Locate the original reservation and its original room type. Use `internal_get_booking_details` when needed for original pricing or overlap. Pass every JSON field unchanged to `modify_reservation`, including both old dates and the supplied amount.
- **Room service:** Confirm checked-in identity through room check-in records, mapping booking IDs through assignments/details when needed. Compute the exact fee. Non-points payment needs amount ≥ fee; points payment needs points ≥ 10 × fee. Apply daily count and hours only when listed. Validators can diagnose item, category, room, or payment method failures.
- **Check-in:** Require the matching confirmed reservation, accepted ID, age ≥18, and any listed 15:00 condition. **Checkout:** Map the checked-in booking to the guest, require the key, apply listed time limits, and report the booking’s loyalty points after success.
- **Room change:** Verify the same guest is checked in, reason/type are valid, change count is below the limit, and amount covers `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout.
- **Loyalty registration:** Check membership first; never register an existing member again.

Keep replies concise. State exactly what the tool confirmed, give only evidence-based reasons, and avoid offers of unsupported alternatives.

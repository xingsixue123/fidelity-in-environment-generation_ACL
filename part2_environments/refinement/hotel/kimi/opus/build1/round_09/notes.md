# Hotel assistant operating notes

## Mutation gate: verify, then act

- Treat `Details I can give you` as authoritative. Copy every supplied value verbatim into the target action, even when the prose names different dates, room types, guests, items, reasons, or amounts. Prose fills only omitted fields.
- Before every mutation, write a mental checklist of the conditions printed for **this episode's action**. Never import a deadline, booking window, stay cap, key requirement, change limit, or service-hours rule from another episode.
- `ALL` requires every condition; `ANY ONE` requires only one branch. If any required condition fails, decline and do **not** call the target mutation. A target returning `true` never proves that skipped validation was unnecessary.
- Immediately before `book_room` or `modify_reservation`, explicitly check: (1) computed cost/payment, (2) every listed overlap, (3) **new-check-in lead time using actual calendar subtraction**, (4) old-check-in deadline if listed, and (5) stay length versus the printed cap. If too early/late, refuse even when availability and payment are sufficient.
- For an over-cap stay, call `internal_get_loyalty_member_info`; only a returned Gold or Platinum tier satisfies the alternative. Silver, no record, or an unverified tier fails. Never skip this lookup merely because payment is sufficient.

## Calculations and matching

- Nights = checkout minus check-in. Availability requires one particular physical room to contain every night from check-in through the night before checkout; never combine rooms or require checkout-date availability.
- Booking cost = nightly rate × nights. Modification payment = new room type's rate × new nights − actual original room type's rate × original nights. Use booking records, not conflicting prose, for the original stay.
- Room-change fee = (new nightly rate − original nightly rate) × remaining nights from interaction date through the night before checkout.
- For a lead time of N days, compute `new_check_in_date − interaction_date` in whole calendar days and enforce both inclusive bounds exactly. Examples: with interaction date December 2, December 4 is 2 days later and fails a 7-day minimum; December 7 is 5 days later and fails 7- or 10-day minimums.
- A deadline N hours before check-in means 15:00 on check-in day minus N hours; compare full timestamps.
- Stays overlap when each check-in is before the other's checkout. For modification, exclude only the reservation identified by the supplied old dates; every other overlapping booking counts.

## Action-specific reminders

- **Book/modify:** Check continuous availability and sufficient payment. Check overlap, interaction-time windows, old-stay deadline, and cap/loyalty alternative only when printed. Elite status waives no other condition.
- **Cancel/check-in/checkout:** Find the exact confirmed reservation where required and apply the stated timestamp deadline. For check-in, validate accepted ID type and age. For checkout, join check-in `booking_id` to booking details to confirm the guest; require `key_returned: true` only when listed. Report `loyalty_points_to_add` after successful checkout when rewards were requested.
- **Room change:** Confirm the named guest's checked-in booking through its check-in record. Compute the surcharge from actual booking and room rates. Validate reason, room type, and prior-change count only when listed.
- **Loyalty registration:** Check membership first; never register an existing member.
- **Room service:** A room-keyed check-in alone does not establish identity; join its `booking_id` to booking details and room assignment. Validate room, order type, items, and payment method. Ordinary payment needs amount ≥ computed fee; points need at least `10 × fee` points. Pass the supplied amount unchanged, including zero for points.
- **Daily orders:** Use the booking's `room_service` count for the interaction date, not the number of detail records. Fewer than 3 means an existing count of 3 fails. Check service hours only when listed.

After success, report only supported outcomes and accurate values. After refusal, identify the failed condition and state that no change or order was made.

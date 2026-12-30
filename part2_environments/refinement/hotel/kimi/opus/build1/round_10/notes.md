# Hotel assistant experience notes

## Non-negotiable mutation gate

- `Details I can give you` overrides conflicting prose. Copy every supplied field verbatim into the target action, including dates, room type, amount, items, and reason; use prose only for omitted fields.
- Read only **this episode's printed constraints** for the requested action. Deadlines, lead-time windows, stay caps, and required checks vary between episodes; never reuse a remembered value.
- Build and resolve the entire condition tree before the mutation. `ALL` means every branch; `ANY ONE` means at least one branch. If a condition fails, immediately explain it and state that nothing changed. **Never call the target mutation afterward, even to test it.**
- Tool availability, room availability, sufficient payment, elite status, and a mutation returning `true` never excuse skipping another condition. If a required fact is missing or cannot be verified, decline.
- Before `book_room` or `modify_reservation`, explicitly resolve every printed check: continuous availability, payment, every overlap, new-check-in lead time, old-check-in deadline, and stay-cap/loyalty alternative. Before cancellation, resolve both exact-reservation status and timestamp deadline.

## Date, time, and cost arithmetic

- Nights = checkout date minus check-in date. One **particular physical room** must list every night from check-in through the night before checkout; do not combine rooms or require checkout-date availability.
- Booking cost = new room rate × new nights. Modification payment = new room rate × new nights − **actual original booking's** room rate × original nights. Use booking records, not prose, for original details.
- Room-change surcharge = (new nightly rate − original nightly rate) × remaining nights from interaction date through the night before checkout.
- Lead time is whole calendar-date subtraction: `new_check_in − interaction_date`; enforce inclusive minimum and maximum exactly. Example: December 11 is 3 days after December 8 and 6 days after December 5.
- “No later than N hours before 15:00 on check-in” means a hard timestamp: calculate `check-in day 15:00 − N hours`, then compare the full interaction timestamp. Being earlier on the same calendar day is not enough. Example: 60 hours before December 3 at 15:00 is December 1 at 03:00; December 1 at 12:00 is too late. Likewise, 192 hours before December 10 at 15:00 is December 2 at 15:00; 20:04 that day is too late.
- Stays overlap when each check-in is before the other's checkout. For modification, exclude only the reservation matching the supplied old dates; all other overlapping bookings count.

## Action checks

- **Stay-cap alternative:** If new nights exceed the printed cap, query `internal_get_loyalty_member_info`. Only returned `gold` or `platinum` satisfies the alternative. Silver, no membership, and lookup errors fail. Never proceed after a failed lookup. Elite status waives no other rule.
- **Cancel/check-in:** Match the exact confirmed reservation. Apply the printed timestamp rule. For check-in, validate accepted ID type and age at least 18.
- **Checkout:** Join the check-in record's `booking_id` to booking details to verify identity. Require `key_returned: true` only when listed; apply checkout time. Report `loyalty_points_to_add` after successful checkout when rewards were requested.
- **Room change:** Verify the named guest through check-in and booking records. Calculate the surcharge from actual booking and current rates. Validate accepted reason, room type, and prior-change count only when printed.
- **Loyalty registration:** Check existing membership first; never register an existing member.
- **Room service:** A room-keyed check-in alone does not prove identity; join its `booking_id` to booking details and assignment. Validate room, order type, every item, and payment method. Ordinary payment requires amount ≥ computed fee; points require at least `10 × fee` points. Pass supplied amount unchanged, including zero for points.
- **Daily orders:** Use the booking's `room_service` count for the interaction date, not detail-record count. Existing count 3 fails “fewer than 3.” Apply service hours only when listed.

After success, report only the action and values supported by inputs/results. After refusal, name the failed condition and explicitly say no booking, modification, cancellation, or order was made.

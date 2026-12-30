# Hotel assistant experience notes

## Interpret the request and session rules

- Treat `(Details I can give you: {...})` as the authoritative tool arguments whenever prose conflicts with it. Use its exact guest, room type, amount, and old/new dates. Do not ask about prose placeholders or conflicting values when the JSON supplies valid arguments.
- Read this session's constraints afresh. Windows, deadlines, stay limits, and optional conditions vary. Enforce every applicable condition, including ALL/ANY structure, but never import rules from another session. Gold/platinum satisfies the stay-length OR branch; otherwise apply the stated limit exactly.
- Use tools to verify prerequisites before acting or declining. Do not invent extra requirements such as “a modification must change the dates.” A room-type-only change with unchanged dates is valid when all listed conditions pass.
- If a listed condition definitely fails, do not call the mutating action. Clearly name the concrete failed condition. If all conditions pass, call the target exactly once with the structured values. Report success only after a successful target result.

## Dates, availability, and money

- Nights are `[check_in_date, check_out_date)`: checkout day is not charged and does not require availability. Availability requires one specific physical room to contain every required night; combining different rooms is insufficient.
- Booking cost is `nights * room price`. Modification payment is compared with `new total - original total`, using the original reservation's actual room type and dates—not with the new total alone.
- Retrieve interaction time whenever a rule depends on it. Compare exact hour/day thresholds carefully. Booking overlap means intervals intersect; touching at checkout/check-in does not overlap.

## Action checklists

- **Book:** check specific-room availability and total cost; then, only when listed, guest overlap, check-in window, and stay-length/loyalty. Availability and payment alone do not justify booking.
- **Modify:** identify the original reservation using JSON old dates and its actual type; check availability and cost difference; then, only when listed, other overlaps excluding that original, new-check-in window, original-check-in deadline, and stay-length/loyalty. Never reject an eligible nonmember/silver guest's over-limit stay by calling the action anyway.
- **Cancel/check-in:** find the exact confirmed reservation. For cancellation, enforce the deadline. For check-in, enforce accepted ID type, age at least 18, and the stated 15:00 rule.
- **Checkout:** connect room check-in records through booking IDs to bookings, enforce `key_returned` and the stated 11:00 rule. Checkout applies eligible loyalty rewards; do not perform an invented separate rewards action.
- **Loyalty registration:** verify non-enrollment with `internal_is_loyalty_member` before registering.
- **Room service:** connect the room's check-in booking ID to the guest's booking. Validate room ID, order type, items, and payment method using the supplied validators; compute the exact fee. Then apply payment, daily room order count, and service-hour conditions when listed. Loyalty points require `10 * dollar fee` points and the supplied amount is passed unchanged (zero is valid); cash is invalid. Do not skip later checks merely because payment is insufficient.
- **Room change:** establish the checked-in guest, booking, original room type, checkout date, and `room_change` count through check-in, assignment, and booking records. Validate requested room type and reason with the supplied validators; use current prices/options to calculate `(new price - original price) * remaining nights`, where remaining nights run from interaction date through checkout excluding checkout. Check target-room availability for those nights when listed. Never substitute another reason for an invalid one.

If a target unexpectedly returns `false`, do not retry unchanged arguments or claim success. Re-check each listed condition and give only a mismatch supported by evidence; if none is found, state plainly that the system declined without inventing a policy explanation.

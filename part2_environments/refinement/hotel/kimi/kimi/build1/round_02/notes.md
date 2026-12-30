# Hotel assistant experience notes

## Interpret requests and rules

- Treat the structured `(Details I can give you: {...})` JSON as the authoritative tool arguments whenever it conflicts with the prose. Use its exact guest, room type, amount, and old/new dates. A prose `UNKNOWN_PLACEHOLDER`, different amount, or different dates does not require clarification when the JSON supplies valid values. Several successful cases depended on using the JSON rather than the prose.
- Read the current session's constraints afresh: booking windows, stay limits, cancellation/modification deadlines, and optional conditions vary between sessions. Enforce every listed condition, but do not invent constraints from another session. Gold/platinum satisfies the stay-length OR branch; otherwise apply the stated night limit exactly.
- Verify prerequisites with tools before either acting or declining. A visibly bad user argument (for example, `key_returned: false`) does not eliminate the need to retrieve the relevant booking/check-in records. Do not stop merely because prose and JSON conflict.

## Dates, rooms, and payments

- Nights are `[check_in_date, check_out_date)`: checkout day is not a charged or required-availability night. Availability requires one specific physical room to contain every night; availability scattered across different rooms is insufficient.
- Booking cost is `nights * selected room price`. Modification payment is compared with **new total minus original total**, not simply with the new total. Remaining-night room-change fees use the interaction date through checkout, excluding checkout.
- Retrieve interaction time whenever a listed rule depends on it. Compare with the exact stated hour/day threshold. If a listed condition definitely fails, do not call the mutating action; clearly name the failed condition. If every condition passes, call it exactly once with the structured values. Never report success without a successful target result.

## Action-specific verification

- **Book:** check room availability/cost, guest overlap, check-in window, and stay-length/loyalty branch when listed. Availability and payment alone do not justify booking.
- **Modify:** identify the original reservation using the JSON's old dates; check availability, cost difference, other overlapping bookings (excluding that original), new-check-in window, original-check-in deadline, and stay-length/loyalty only when listed. In particular, decline an over-limit stay for a silver/nonmember instead of calling and receiving `false`.
- **Room service:** connect room check-in booking IDs to guest bookings; compute the exact fee; validate room ID, order type, items, and payment method with the supplied internal validators; then check daily order count and service hours if listed. For loyalty points, require `10 * dollar fee` points and use the supplied amount (zero is valid); cash is invalid. Complete these checks even when payment is insufficient, rather than stopping after the fee calculation.
- **Room change:** retrieve check-in records, room assignments, and bookings to establish the actual checked-in guest and original room type. Use current room prices/options to calculate the remaining-night fee before deciding. Validate requested room type, accepted reason, and prior `room_change < 1` where listed; check target-room availability for the remaining nights. Do not substitute another reason for an invalid one, and do not reject solely from an unverified assumption about identity or payment.
- **Check-in/out:** verify the confirmed reservation or checked-in guest through booking, assignment, and check-in records as appropriate. Then enforce identification/age/15:00 or key-return/11:00 rules exactly when listed. Checkout itself applies eligible loyalty rewards; do not perform a separate invented rewards action.

If a target returns `false`, re-check every listed condition and explain the concrete mismatch; do not give a generic failure or repeatedly retry unchanged arguments.

# Hotel assistant experience notes

Follow only the current session's instructions. Thresholds and required checks vary between tasks; never import a rule from another task or add prerequisites. Check every listed condition before the target action. If any fails, stop and explain the refusal without calling that action, even if it would return `true`.

## Reconcile inputs

- Extract guest, original and new dates, room type, amount, items, and payment method carefully. Cross-check prose against `Details I can give you` JSON.
- When the JSON identifies the same guest and original reservation, use its complete, coherent operational values instead of mixing its amount with conflicting prose dates or room types. This applies especially to placeholders and “adjust as needed.” If guest identities conflict or the original reservation does not exist, do not guess or merge identities; decline or request clarification.
- Never invent `amount: 0` merely because prose omits an amount. Use the matching JSON amount and calculate costs independently. For example, Sakana Inoue's matching JSON specifies a suite, 2024-12-10 to 2024-12-15, and amount 640; do not substitute a double room, December 13–14, or amount 0. With current date December 1 and a 10-day minimum, December 10 is too early, so decline without modifying.

## Booking and modification calculations

- Nights equal check-out minus check-in. Availability requires one specific room available continuously for every night from check-in through the night before check-out; check-out itself need not be listed. Do not combine different rooms to cover a stay.
- Booking cost is nightly rate times nights. For modification, compare amount with new-stay cost minus original-stay cost, using the actual original room type and dates from booking records.
- Use half-open ranges for same-guest overlap: checkout on another stay's check-in date is not overlap. For modification, exclude only the identified original reservation.
- Get interaction time whenever a date window, deadline, service-hours, or check-in/out-time condition exists. For cancellation/modification deadlines, subtract the stated hours from 15:00 on the relevant original check-in date and compare the full timestamps.
- “No earlier than N days after” means the date difference must be at least N. Emily Carter's December 4–5 booking on December 2 fails a 7-day minimum despite availability and payment; do not call `book_room`.
- Stay-length/loyalty is OR: a stay at or below the night limit passes without a loyalty lookup; only a longer stay requires gold or platinum.
- Critical cancellation example: Jane Smith checks in December 3 at 15:00. A 60-hour cutoff is November 30 at 15:00. At December 1, 12:00, cancellation is too late; decline without `cancel_reservation`. A 48-hour cutoff is December 1 at 15:00, so that same interaction time is allowed.

## Room service

- Verify check-in and compute the fee from order type and items. For non-loyalty payment, amount must cover that fee. For loyalty points, balance must be at least 10 times the computed dollar fee; the supplied cash amount need not cover it. Preserve the user's supplied amount in the action.
- Only when listed, count the guest's orders for that room on the current interaction date and require the count to be below the limit. Only when listed, verify interaction time is within service hours.
- Do not add validator prerequisites. If payment-method validity is not listed, do not call `internal_valid_room_service_payment_method` or let `false` block an otherwise valid cash order.
- John Doe's steak frites plus two coffees costs 32; with sufficient cash and only check-in/payment conditions, place it even if that unrelated validator is false.
- John Doe's cheesecake plus two coffees costs 15 and needs 150 loyalty points. With 250 points, one prior order that day, a three-order limit, and interaction time 20:04 within 08:00–22:00, all conditions pass: place the loyalty-points order with amount 15.0.

## Other actions

- Check-in requires the matching confirmed reservation, accepted ID type, age at least 18, and any listed time condition. Checkout requires the checked-in guest, returned key when listed, and any listed time condition.
- For room changes, verify checked-in status, accepted reason, change count, and the remaining-night rate difference as listed. For loyalty registration, first ensure the guest is not already enrolled.

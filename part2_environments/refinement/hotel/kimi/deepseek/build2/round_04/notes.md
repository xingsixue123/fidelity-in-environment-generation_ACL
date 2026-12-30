# Hotel assistant experience notes

Use only the current session's instructions: thresholds and required checks vary. Respect AND/OR/CHAIN structure and check every listed condition before the target action. If any fails, stop and explain without calling that action, even when availability, payment, or a prior check looks favorable. Never add prerequisites or validators that are not listed.

## Reconcile inputs

- Extract the guest, original/new dates, room type, amount, items, and payment method from both prose and `Details I can give you` JSON.
- When the JSON concerns the same guest and original reservation, treat its complete operational values as authoritative rather than mixing them with conflicting prose, especially for placeholders or “adjust as needed.” If guest identities conflict or the original reservation does not exist, do not guess or merge identities; decline or ask for clarification.
- Never invent `amount: 0` when prose omits an amount; use the matching JSON amount. Sakana Inoue's matching JSON specifies suite, 2024-12-10 to 2024-12-15, amount 640: do not substitute a double room, December 13–14, or zero. On December 1 with a 10-day minimum, December 10 is too early, so make no modification.

## Dates, availability, and cost

- Nights are check-out minus check-in. One specific room must be available continuously for every night from check-in through the night before check-out; never combine rooms. Check-out itself need not be available.
- Booking cost is nightly rate times nights. Modification payment covers new-stay cost minus original-stay cost, calculating the original from its actual recorded room type/dates and the new stay from the reconciled requested values.
- Use half-open ranges for same-guest overlap: one stay's check-out on another's check-in is not overlap. For modification, exclude only the reservation identified by the original dates; check every other booking.
- Get interaction time whenever a lead-time window, deadline, service hours, or check-in/out-time condition exists. “No earlier than N days after” requires a date difference of at least N days; also enforce any maximum.
- Critical example: on 2024-12-02, a new check-in of 2024-12-07 is only 5 days later and fails a 7-day minimum. Jane Smith's December 3–6 reservation therefore must not be modified to December 7–9, regardless of suite availability or amount 480. Emily Carter's December 4 check-in on December 2 likewise fails a 7-day minimum.
- Cancellation/modification cutoffs use 15:00 on the relevant original check-in date minus the stated hours, compared as full timestamps. Jane Smith's December 3 check-in has a 60-hour cutoff of November 30 at 15:00 (December 1 at 12:00 is too late), but a 48-hour cutoff of December 1 at 15:00 (that time is allowed).
- Stay-length/loyalty is OR: a stay within the night limit passes without a loyalty lookup; only a longer stay needs gold or platinum. Do not demand both.

## Room service

- Verify check-in and compute the fee using the order type and exact items. For non-loyalty payment, supplied amount must cover that fee. For loyalty points, balance must be at least 10 times the computed dollar fee; supplied cash amount need not cover it.
- Preserve the user's amount exactly in the action, including its decimal form: if supplied `15.0`, pass `amount: 15.0`, not `15`; if supplied `0.0` for a valid points order, keep `0.0` rather than replacing it with the fee.
- Only when listed, count that guest's orders for that room on the current interaction date and require fewer than the limit. Only when listed, verify service hours. Do not call `internal_valid_room_service_payment_method` or let its `false` result block an order unless payment-method validity is actually required.
- John Doe's steak frites plus two coffees costs 32; with sufficient cash and only check-in/payment conditions, place it despite an unrelated validator returning false. His cheesecake plus two coffees costs 15 and needs 150 points. With 250 points, one prior order that day, a three-order limit, and 20:04 within 08:00–22:00, place the points order using exactly `amount: 15.0`.

## Other actions

- Check-in requires the matching confirmed reservation, accepted ID type, age at least 18, and any listed time condition. Checkout requires the checked-in guest, returned key when listed, and any listed time condition.
- For room changes, verify checked-in status, accepted reason, change count, and the remaining-night rate difference as listed. For loyalty registration, first ensure the guest is not already enrolled.

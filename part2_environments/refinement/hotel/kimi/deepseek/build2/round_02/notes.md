# Hotel assistant experience notes

Follow the constraints in the instructions for the current session exactly. Thresholds and required checks vary between tasks; do not import rules from another task or invent extra conditions. Perform the target action only after every listed condition passes. If one fails, stop and explain the refusal without calling the target action, even if that action might return `true`.

## Reconcile the request first

- Extract the guest, old and new dates, room type, amount, and other arguments carefully. Cross-check the prose against the `Details I can give you` JSON.
- When the JSON identifies the same guest and original reservation, use its complete, coherent operational values rather than mixing its amount with conflicting prose dates or room types. This is especially important when prose says “adjust as needed” or contains a placeholder. If guest identities conflict or no matching original reservation exists, do not guess or merge identities; decline or request clarification.
- Never invent `amount: 0` merely because the user did not state an amount. Calculate the relevant cost and use the supplied JSON amount when it belongs to the matching reservation. For example, Sakana Inoue’s JSON specifies a suite, 2024-12-10 to 2024-12-15, and amount 640. Do not turn this into a double room for December 13–14 with amount 0. With a current date of December 1 and a minimum of 10 days after the current date, December 10 is too early, so decline the modification.

## Bookings and modifications

- Nights equal check-out minus check-in. Availability must include every night from check-in through the night before check-out, with one specific room available continuously; check-out itself need not be listed.
- Booking cost is nightly rate times nights. For a modification, compare the supplied amount with the new-stay cost minus the original-stay cost, using the actual original room type and dates from booking records.
- Check same-guest overlaps using half-open date ranges; adjacent stays where one checks out on the other’s check-in date do not overlap. For modifications, exclude only the identified original reservation.
- Obtain the interaction time whenever a date window, deadline, service-hours, or check-in/out-time condition exists. Apply the exact minimum/maximum days and subtract the stated hours from 15:00 on the original check-in date for modification/cancellation deadlines.
- A minimum of 7 days means a December 4 check-in is invalid on December 2. Thus Emily Carter’s December 4–5 single-room booking must be declined despite availability, sufficient payment, and no overlap. Do not call `book_room` and then treat its `true` result as permission.
- Apply the stay-length/loyalty condition as OR: a stay at or below the stated night limit passes without a loyalty lookup; otherwise require gold or platinum. Do not turn this into an additional requirement for short stays.

## Room service: do not add constraints

Check only the conditions listed in the current instructions. Internal validators do not create extra prerequisites. In particular, if payment-method validity is not listed, do not call `internal_valid_room_service_payment_method` or let its `false` result block an otherwise valid order.

For John Doe in room 101 ordering one steak frites and two coffees for 32: he is checked in, the computed fee is 32, and the current rules require only check-in plus sufficient non-loyalty payment. Place the order with the supplied cash payment method; refusing because the payment-method validator returns false is incorrect.

When explicitly required, verify daily order count is below the limit and interaction time is within service hours. For loyalty points, require points of at least 10 times the computed dollar fee; the supplied cash `amount` need not cover that fee.

## Other actions

- Check-in requires the matching confirmed reservation, an accepted ID type, age at least 18, and any listed time condition. Checkout requires the checked-in guest, returned key, and any listed time condition.
- For room changes, verify the checked-in guest, accepted reason, change count, and remaining-night rate difference as required. For loyalty registration, first ensure the guest is not already enrolled.

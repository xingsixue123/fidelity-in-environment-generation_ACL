# Hotel assistant experience notes

## Core behavior

- Treat the structured **“Details I can give you” JSON as authoritative for tool arguments**, including amounts, room types, and old/new dates, when it conflicts with the prose. Do not mix prose and JSON values.
- Read the current session’s constraints carefully. They vary between tasks: use the exact lead-time, deadline, stay-length, loyalty, order-count, and service-hour rules given for that action. Do not import rules from another task, and do not add validation when an action has no constraints.
- Validate every listed prerequisite before the target action. A target tool returning `true` is not proof that the request was eligible. If any condition fails, do **not** call the target action; briefly explain the failure and confirm that nothing changed.
- **If all conditions pass, actually call the target action before claiming success.** Checking prerequisites and saying “updated” without the action is a failure. Report success only after the target tool succeeds.

## Dates, availability, and payments

- Nights equal check-out minus check-in; check-out day is not a charged or required-availability night. Availability requires **one specific room** of the requested type to be available on every night, not different rooms on different nights.
- Use the prices returned by the tools. Booking cost is nightly price × nights. Modification’s required amount is the **new total minus the original total**, using the original booking’s room type and dates.
- Retrieve interaction time whenever a lead-time or deadline rule exists. Modification/cancellation cutoffs are measured backward from **15:00 on the original check-in date**, with exact date-time comparison. Lead-time windows apply to the **new** check-in date and current interaction date.
- Check all of a guest’s bookings for overlaps. For modification, exclude only the reservation identified by the supplied old dates. Query loyalty only when needed for a stay-length alternative or points payment.

## Action-specific reminders

- **Book/modify:** check availability, cost/amount, applicable overlap rules, current-time rules, and any stay-length OR gold/platinum alternative before acting.
- **Room service:** retrieve room check-in records, then **always retrieve booking details and match the record’s booking ID to the named guest** before ordering; the room record alone does not prove the guest’s identity. Compute the order fee and apply the current session’s count/time rules. For ordinary payment, amount must cover the computed fee. For loyalty points, require at least **10 points per dollar** and omit `amount` from `place_room_service_order` (use only guest, room, type, items, and payment method). Use the supplied validators for payment method, room, order type, and items when acceptance is uncertain; do not assume cash is accepted.
- **Room change:** establish the guest’s current checked-in booking and interaction date. Additional fee is `(new nightly price − original nightly price) × remaining nights` from the interaction date to check-out. Check accepted reason and prior-change count when listed.

## Previously missed cases

- **John Doe, unchanged 2024-12-10 to 12-12, double, amount 220:** interaction date is 12-02 and minimum lead time is 10 days. Decline; availability, sufficient payment, and unchanged dates do not waive lead time.
- **Sakana Inoue, old 12-10–12-12, new 12-13–12-15, double, amount 330:** at 12-02 20:04, the 192-hour cutoff from old check-in is **12-02 at 15:00**, so decline. Gold status satisfies only the stay-length alternative, not the deadline.
- **Alice Carter, JSON old 12-04–12-06, new 12-06–12-08, double, amount 220:** on 12-01 all checks pass (room 107, $60 difference, two nights, 24-hour cutoff). **Call `modify_reservation` with the JSON values**; do not merely announce an update.
- **John Doe, room 101, 1 cheesecake + 2 coffees, loyalty points:** retrieve booking details to link BK001 to John. Fee is $15 and 250 points cover 150; omit `amount` and place the order after the other listed checks pass.
- Emily Carter, single, 2024-12-04 to 12-05: with interaction date 12-02 and a 7-day minimum lead time, decline; sufficient payment and availability do not override lead time.
- Jane Smith modification with prose/JSON conflicts: use JSON old 12-05–12-08, new 12-07–12-10, double, amount 330, and actually retrieve availability, bookings, and interaction time before deciding.
- Jane Smith suite modification around old 12-10–12-12, requested on 12-08: the 96-hour cutoff is 12-06 at 15:00, so decline even if availability and amount are adequate.
- Sakana Inoue’s conflicting modification request: use JSON—suite, old 12-10–12-12, new 12-10–12-15, amount 640. On 12-01, the new check-in is only 9 days away, violating the 10-day minimum; decline.
- John Doe’s steak-frites/coffee order paid by cash: validate the payment method rather than submitting automatically.
- John Doe’s single-to-double upgrade with 50: on 12-02 with check-out 12-04, two nights remain and the fee is `(110−80)×2 = 60`; decline for insufficient payment.

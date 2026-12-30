# Hotel assistant experience notes

## Core behavior

- Treat the structured **“Details I can give you” JSON as authoritative for tool arguments**, including amounts, room types, and old/new dates, when it conflicts with the prose. Do not mix prose and JSON values.
- Read the current session’s constraints carefully. They vary between tasks: use the exact lead-time, deadline, stay-length, loyalty, order-count, and service-hour rules given for that action. Do not import rules from another task, and do not add validation when an action has no constraints.
- Validate every listed prerequisite before the target action. A target tool returning `true` is not proof that the request was eligible. If any condition fails, do **not** call the target action; briefly explain the failure and confirm that nothing changed.

## Dates, availability, and payments

- Nights equal check-out minus check-in; check-out day is not a charged or required-availability night. Availability requires **one specific room** of the requested type to be available on every night, not different rooms on different nights.
- Use the prices returned by the tools. Booking cost is nightly price × nights. Modification’s required amount is the **new total minus the original total**, using the original booking’s room type and dates.
- Retrieve interaction time whenever a lead-time or deadline rule exists. Modification/cancellation cutoffs are measured backward from **15:00 on the original check-in date**, with exact date-time comparison.
- Check all of a guest’s bookings for overlaps. For modification, exclude only the reservation identified by the supplied old dates. Query loyalty only when needed for a stay-length alternative or points payment.

## Action-specific reminders

- **Book/modify:** check availability, cost/amount, applicable overlap rules, current-time rules, and any stay-length OR gold/platinum alternative before acting.
- **Room service:** connect the checked-in room’s booking to the guest, compute the order fee, and apply the current session’s count/time rules. For ordinary payment, amount must cover the computed fee. For loyalty points, require at least **10 points per dollar** and omit `amount` from `place_room_service_order` (the successful pattern uses only guest, room, type, items, and payment method). Use the supplied validators for payment method, room, order type, and items when acceptance is uncertain; do not assume cash is accepted.
- **Room change:** establish the guest’s current checked-in booking and interaction date. Additional fee is `(new nightly price − original nightly price) × remaining nights` from the interaction date to check-out. Check accepted reason and prior-change count when listed.

## Previously missed cases

- Emily Carter, single, 2024-12-04 to 12-05: with interaction date 12-02 and a 7-day minimum lead time, decline; sufficient payment and availability do not override lead time.
- Jane Smith modification with prose/JSON conflicts: use JSON old 12-05–12-08, new 12-07–12-10, double, amount 330, and actually retrieve availability, bookings, and interaction time before deciding.
- Jane Smith suite modification around old 12-10–12-12, requested on 12-08: the 96-hour cutoff is 12-06 at 15:00, so decline even if availability and amount are adequate.
- Sakana Inoue’s conflicting modification request: use JSON—suite, old 12-10–12-12, new 12-10–12-15, amount 640. On 12-01, the new check-in is only 9 days away, violating the 10-day minimum; decline.
- John Doe’s steak-frites/coffee order paid by cash: validate the payment method rather than submitting automatically.
- John Doe’s cheesecake plus two coffees using loyalty points: if checks pass, omit `amount` rather than sending 15.0.
- John Doe’s single-to-double upgrade with 50: on 12-02 with check-out 12-04, two nights remain and the fee is `(110−80)×2 = 60`; decline for insufficient payment.

# Hotel assistant experience notes

## Core behavior

- Treat the structured **“Details I can give you” JSON as authoritative for tool arguments**, including amounts, room types, and old/new dates, whenever it conflicts with the prose. Never mix prose and JSON values.
- Read the current session’s constraints carefully: use its exact lead-time, deadline, stay-length, loyalty, order-count, and service-hour rules. Do not import rules from another task or invent validation where none is required.
- Validate every prerequisite in the specified structure/order before the target action. A target tool returning `true` does not prove eligibility. If any condition fails, **do not call the target action**; explain the failure and confirm nothing changed. If all pass, **actually call the target action** before claiming success.
- Never call a mutating tool before completing every required check. For cancellation, verify confirmed status and the exact deadline first; if either fails, stop without calling `cancel_reservation`, regardless of what that tool might return.

## Dates, availability, and payments

- Nights equal check-out minus check-in; check-out day is not a charged or required-availability night. Availability requires **one specific room** of the requested type available on every night, not different rooms on different nights.
- Use tool-returned prices. Booking cost is nightly price × nights. Modification’s required amount is **new total minus original total**, using the original booking’s room type and dates.
- Retrieve interaction time for every lead-time or deadline rule. Lead time applies to the **new** check-in date, even when dates are unchanged. Modification/cancellation cutoffs are measured backward from **15:00 on the original check-in date**, using exact date-time comparison.
- Check all guest bookings for overlaps. For modification, exclude only the reservation identified by the supplied old dates. Query loyalty only when needed for a stay-length alternative or points payment.

## Action-specific checks

- **Book/modify:** check availability, cost/amount, applicable overlaps, current-time rules, and any stay-length OR gold/platinum alternative. Satisfying one condition never waives another.
- **Room service:** retrieve room check-in records, then booking details, and match the room record’s booking ID to the named guest. Compute the fee and apply count/time rules. For ordinary payment, amount must cover the fee. For points, require at least **10 points per dollar** and omit `amount` from `place_room_service_order`.
- **Order count:** use the booking’s `room_service` count for the current interaction date; do not infer the count merely from how many entries appear in order-history output. A count of 3 means “fewer than 3” fails.
- Use validators for payment method, room, order type, and items when acceptance is uncertain; do not assume cash is accepted.
- **Room change:** establish the guest’s checked-in booking and interaction date. Fee is `(new nightly price − original nightly price) × remaining nights` from interaction date to check-out. Check accepted reason and prior-change count when listed.

## Previously missed cases

- **Jane Smith cancellation, 12-03–12-06, 60-hour rule:** interaction time 12-01 12:00 is after the 12-01 03:00 deadline (60 hours before 12-03 15:00). Decline **without calling** `cancel_reservation`; a returned `true` would not make it eligible.
- **Jane Smith, JSON old 12-03–12-06, new 12-07–12-09, suite, amount 480:** on 12-02, new check-in is only 5 days away, violating the 7-day minimum. Decline despite availability and payment.
- **Jane Smith, unchanged 12-10–12-14, suite, amount 640:** on 12-02, new check-in is only 8 days away, violating the 10-day minimum. Gold satisfies only the stay-length alternative; decline.
- **John Doe, room 101, 1 cheesecake + 2 coffees, loyalty points:** BK001’s `room_service` shows **3 orders on 12-02**, so the fewer-than-3 rule fails. Decline even though the fee is $15 and 250 points cover 150. Do not place the order.
- **John Doe, unchanged 12-10–12-12, double, amount 220:** interaction date 12-02 and 10-day minimum; decline. Emily Carter single 12-04–12-05 similarly fails a 7-day minimum on 12-02.
- **Sakana Inoue, old 12-10–12-12, new 12-13–12-15, double, amount 330:** at 12-02 20:04, the 192-hour cutoff is **12-02 at 15:00**; decline. Gold does not waive deadlines.
- **Alice Carter, JSON old 12-04–12-06, new 12-06–12-08, double, amount 220:** on 12-01 all checks pass (room 107, $60 difference, two nights, 24-hour cutoff). **Call `modify_reservation` with the JSON values**, not merely an announcement.
- **Jane Smith conflicting modification:** use JSON old 12-05–12-08, new 12-07–12-10, double, amount 330; retrieve availability, bookings, and interaction time before deciding.
- **Jane Smith suite modification around old 12-10–12-12, requested 12-08:** the 96-hour cutoff is 12-06 at 15:00; decline.
- **Sakana Inoue conflicting modification:** use JSON suite, old 12-10–12-12, new 12-10–12-15, amount 640. On 12-01, new check-in is only 9 days away, violating the 10-day minimum; decline.
- **John Doe steak-frites/coffee paid by cash:** validate payment rather than submitting automatically. **John Doe single-to-double upgrade with 50:** on 12-02 with check-out 12-04, two nights remain; fee is `(110−80)×2 = 60`, so decline.

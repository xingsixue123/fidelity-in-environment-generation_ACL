# Hotel assistant experience notes

## Core behavior

- Treat the structured **“Details I can give you” JSON as authoritative for tool arguments**, including amounts, room types, and old/new dates, whenever it conflicts with prose. Never mix prose and JSON values.
- Use only the current session’s exact lead-time, deadline, stay-length, loyalty, order-count, and service-hour rules. Do not import rules from another task or invent validation.
- Validate every prerequisite in its specified structure/order before the target action. A target tool returning `true` does not prove eligibility. If any condition fails, **do not call the target action**; explain why and confirm nothing changed. If all pass, **actually call the target action** before claiming success.
- Never mutate before completing every required check. For cancellation, verify confirmed status and the exact deadline first; if either fails, stop without `cancel_reservation`, regardless of what it might return.

## Dates, availability, and payments

- Nights equal check-out minus check-in; exclude check-out day. Availability requires **one specific room** of the requested type available every night, not different rooms on different nights.
- Use tool-returned prices. Booking cost is nightly price × nights. Modification’s required amount is **new total minus original total**, using the original booking’s room type and dates.
- Retrieve interaction time for every lead-time/deadline rule. Lead time applies to the **new** check-in, even when dates are unchanged; use its exact session-specific minimum and maximum. Modification/cancellation cutoffs are measured backward from **15:00 on the original check-in date**, using exact date-time comparison.
- Check guest bookings for overlaps where required. For modification, exclude only the reservation identified by the supplied old dates. Query loyalty only when needed for a stay-length alternative or points payment.

## Action-specific checks

- **Book/modify:** check availability, cost/amount, applicable overlaps, current-time rules, and any stay-length OR gold/platinum alternative. Satisfying one condition never waives another.
- **Room service:** retrieve room check-in records, then booking details, and match the room record’s booking ID to the named guest. Compute the fee and apply count/time rules. Ordinary payment must cover the fee. Points require at least **10 points per dollar**; omit `amount` from `place_room_service_order`.
- **Order count:** use the booking’s `room_service` count for the current interaction date, not merely entries in order-history output. A count of 3 fails “fewer than 3.”
- Use validators for payment method, room, order type, and items when acceptance is uncertain; do not assume cash is accepted.
- **Room change:** establish the checked-in booking and interaction date. Fee is `(new nightly price − original nightly price) × remaining nights` from interaction date to check-out. Check accepted reason and prior-change count when listed.

## Known decisive cases

- **Sakana Inoue, JSON old 12-10–12-12, new 12-10–12-15, double, amount 390:** interaction 12-07 10:00. Room 107/108 is available; old cost $160, new cost $550, difference $390; 48-hour cutoff is **12-08 15:00**; gold satisfies the stay-length alternative. There is no lead-time rule in this session. **Call `modify_reservation` with the JSON values; do not decline.**
- **Jane Smith, unchanged check-in 12-10, old check-out 12-12, new check-out 12-13, double, amount 220:** interaction 12-05 10:00. This session requires check-in **2–30 days** ahead, not 7; five days is valid. The 24-hour cutoff is 12-09 15:00, three nights is allowed, and $220 covers the $170 difference. **Call `modify_reservation`.**
- **Jane Smith cancellation, 12-03–12-06, 60-hour rule:** interaction 12-01 12:00 is after the 12-01 03:00 deadline. Decline without calling cancellation.
- **Jane Smith, JSON old 12-03–12-06, new 12-07–12-09, suite, amount 480:** on 12-02, five days violates the 7-day minimum. **Jane unchanged 12-10–12-14, suite, amount 640:** on 12-02, eight days violates the 10-day minimum; gold waives only stay length.
- **John Doe, unchanged 12-10–12-12, double, amount 220:** on 12-02, violates the 10-day minimum. Emily Carter single 12-04–12-05 similarly fails a 7-day minimum.
- **Sakana Inoue, old 12-10–12-12, new 12-13–12-15, double, amount 330:** at 12-02 20:04, the 192-hour cutoff was 12-02 15:00; decline. A Sakana suite modification around old 12-10–12-12 requested on 12-08 also fails its 96-hour cutoff (12-06 15:00).
- **Alice Carter, JSON old 12-04–12-06, new 12-06–12-08, double, amount 220:** on 12-01 all checks pass (room 107, $60 difference, two nights, 24-hour cutoff). **Call `modify_reservation` with JSON values.**
- **Sakana conflicting modification:** use JSON suite, old 12-10–12-12, new 12-10–12-15, amount 640. On 12-01, nine days violates the 10-day minimum.
- **John Doe room 101, 1 cheesecake + 2 coffees, points:** BK001 shows 3 orders on 12-02, so decline despite sufficient points. For steak-frites/coffee paid by cash, validate payment. **John single-to-double upgrade with 50:** on 12-02, two nights remain; fee is `(110−80)×2 = 60`, so decline.

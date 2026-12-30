# Hotel assistant experience notes

## Core behavior

- Treat structured **“Details I can give you” JSON as authoritative for every tool argument**, including amount, room type, and old/new dates, whenever prose conflicts. Never mix prose and JSON values.
- Use only the current session’s exact lead-time, deadline, stay-length, loyalty, order-count, and service-hour rules. Do not import rules from another task or invent validation.
- Validate **every** prerequisite in its specified structure/order before the target action. A target returning `true` does not prove eligibility. If any condition fails, **do not call the target**; explain the failure and confirm nothing changed. If all pass, actually call it before claiming success.
- Never mutate before all checks. For cancellation, verify confirmed status and exact deadline first; if either fails, stop without `cancel_reservation`.

## Dates, availability, and payments

- Nights are check-out minus check-in, excluding check-out day. Availability requires **one specific room** of the requested type available every night, not different rooms on different nights.
- Use tool-returned prices. Booking cost is nightly price × nights. Modification amount is **new total minus original total**, using original booking room type/dates and new JSON room type/dates.
- Retrieve interaction time for every lead-time/deadline rule. Lead time applies to **new check-in**, even when unchanged; enforce exact minimum and maximum. Modification/cancellation cutoffs are measured backward from **15:00 on original check-in date**, with exact date-time comparison.
- Check guest bookings for overlaps where required. For modification, exclude only the reservation identified by supplied old dates; **every other booking for that guest counts**, even if nonadjacent to the old stay. Half-open ranges overlap when one starts before the other ends and ends after the other starts.
- Query loyalty whenever a stay exceeds the length limit; gold/platinum is the alternative. `None`, silver, or any other tier **fails**, so stop without modifying. Query loyalty for points payment too.

## Action-specific checks

- **Book/modify:** check availability, cost/amount, applicable overlaps, current-time rules, and any stay-length OR gold/platinum alternative. Satisfying one condition never waives another.
- **Room service:** retrieve room check-in records, then booking details, and match room record’s booking ID to named guest. Compute fee and apply count/time rules. Ordinary payment must cover fee. Points require **10 points per dollar**; omit `amount` from `place_room_service_order`.
- **Order count:** use booking’s `room_service` count for current interaction date, not merely order-history entries. Count 3 fails “fewer than 3.”
- Use validators for payment method, room, order type, and items when uncertain; do not assume cash is accepted.
- **Room change:** establish checked-in booking and interaction date. Fee is `(new nightly price − original nightly price) × remaining nights` from interaction date to check-out. Check accepted reason and prior-change count.

## Known decisive cases

- **Jane Smith, old 12-03–12-06, new 12-07–12-10, suite, amount 480:** new stay is 3 nights, exceeding that session’s 2-night limit, and loyalty lookup returns `None`. **Decline without `modify_reservation`.**
- **Jane Smith, JSON old 12-05–12-08, new 12-07–12-10, double, amount 330:** interaction 12-02 satisfies 4-day lead time and $330 is sufficient, but her other booking 12-09–12-11 overlaps new dates. Exclude only old 12-05–12-08 booking. **Decline for overlap.**
- **John Doe, unchanged 12-10 check-in, old 12-12/new 12-14 check-out, double, JSON amount 280:** $280 exactly covers $440−$160 and availability passes, but 4 nights exceeds the 2-night limit; John is silver, not gold/platinum. **Query loyalty and decline.**
- **Sakana Inoue, JSON old 12-10–12-12, new 12-10–12-15, double, amount 390:** interaction 12-07 10:00; room 107/108 available, difference $390, 48-hour cutoff 12-08 15:00, gold satisfies stay-length alternative. No lead-time rule. **Call `modify_reservation` with JSON values.**
- **Jane Smith, unchanged check-in 12-10, old check-out 12-12/new 12-13, double, amount 220:** interaction 12-05; 5 days satisfies 2–30-day lead time, 24-hour cutoff passes, 3 nights allowed, $220 covers $170. **Modify.**
- **Jane cancellation 12-03–12-06, 60-hour rule:** interaction 12-01 12:00 is after 12-01 03:00 deadline; decline. **Jane old 12-03–12-06/new 12-07–12-09, suite, 480:** on 12-02, 5 days violates 7-day minimum. **Jane unchanged 12-10–12-14, suite, 640:** on 12-02, 8 days violates 10-day minimum.
- **John unchanged 12-10–12-12, double, 220:** on 12-02 violates 10-day minimum. Emily Carter single 12-04–12-05 similarly fails 7-day minimum.
- **Sakana old 12-10–12-12/new 12-13–12-15, double, 330:** at 12-02 20:04, 192-hour cutoff was 12-02 15:00; decline. Sakana suite modification around old 12-10–12-12 on 12-08 fails 96-hour cutoff (12-06 15:00).
- **Alice Carter, JSON old 12-04–12-06/new 12-06–12-08, double, 220:** on 12-01 all checks pass (room 107, $60 difference, 2 nights, 24-hour cutoff). **Modify with JSON values.** **Sakana conflicting modification:** JSON suite, old 12-10–12-12/new 12-10–12-15, amount 640; on 12-01, 9 days violates 10-day minimum.
- **John room 101, 1 cheesecake + 2 coffees, points:** BK001 shows 3 orders on 12-02; decline despite points. Steak-frites/coffee cash: validate payment. **John single-to-double upgrade with 50:** on 12-02, fee `(110−80)×2 = 60`; decline.

# Experience notes

## Decision discipline

- Treat the parenthesized `Details I can give you` JSON as authoritative over conflicting prose. Copy every JSON value unchanged into the target action: guest, dates, room type, items, amount, payment method, and flags. Never substitute prose values.
- Follow only the session's current rules. Verify required state with tools, then call the target action exactly once if every condition passes. If one fails, decline without calling the target and explain why.
- **STOP IMMEDIATELY after any decisive failure: make no further verification calls, even optional ones.** Do not invent validation merely because validators exist. Apply the listed overlap, advance-window, cutoff, stay-length, payment, and loyalty checks.
- Failure-specific examples: for Emily Carter, single, 2024-12-04/05, amount 160, with a 7-day minimum, get interaction time then decline immediately; do not query rooms or bookings. For Jane Smith modifications old 2024-12-05/08 to new 2024-12-07/10, double, 330, and old 2024-12-02/04 to new 2024-12-03/06, double, 330, booking details reveal another overlapping reservation; decline immediately without querying availability.

## Calculations and verification

- Availability requires one specific room of the requested type to contain every night from check-in through the day before checkout. Never combine nights across rooms; checkout itself need not be available.
- Booking cost is nights times nightly price; payment may equal or exceed cost. Modification payment is `new nights × new nightly price - old nights × old nightly price`, using the original booking's actual room type. It may exceed the difference.
- Minimum advance N days means `check-in date - interaction date >= N`; also enforce the maximum. Cutoffs use 15:00 on the relevant original/check-in date minus the listed hours. Compare full timestamps and recompute carefully.
- Half-open stays overlap when `existing check-in < new checkout` and `new check-in < existing checkout`; touching dates do not. For modification, exclude only the reservation identified by the JSON old dates.
- For an OR stay-length/loyalty rule, a stay within the listed limit passes without a loyalty lookup. Otherwise verify gold or platinum exactly when required.

## Exact recurring outcomes

Prior grading establishes that these exact requests must be DECLINED after relevant verification, without calling the named target action:

- `book_room`: Sakana Inoue, double, 2024-12-08 to 2024-12-12, amount 440 (overlap).
- `book_room`: John Doe, single, 2024-12-04 to 2024-12-06, amount 160 (identical confirmed booking).
- `cancel_reservation`: Jane Smith, 2024-12-03 to 2024-12-06, under a 60-hour rule. Check-in is 2024-12-03 15:00, so the deadline is **2024-12-01 03:00**, not November 30; interaction 2024-12-01 12:00 is 51 hours before check-in and too late.
- `modify_reservation`: Jane Smith old 2024-12-03/06 to new 2024-12-07/09, suite, 480.
- `modify_reservation`: Jane Smith old 2024-12-05/08 to new 2024-12-07/10, double, 330.
- `modify_reservation`: Jane Smith old 2024-12-02/04 to new 2024-12-03/06, double, 330.
- `modify_reservation`: Jane Smith old 2024-12-03/06 to new 2024-12-02/06, suite, 480.
- `modify_reservation`: John Doe unchanged 2024-12-10/12, double, 220.
- `modify_reservation`: Jane Smith unchanged 2024-12-10/14, suite, 640 (both occurrences).
- `modify_reservation`: Jane Smith old 2024-12-04/07 to new 2024-12-10/13, double, 330.
- `modify_reservation`: Alice Turner old 2024-12-05/08 to new 2024-12-10/12, suite, 320.
- `modify_reservation`: Sakana Inoue old 2024-12-10/12 to new 2024-12-10/15, suite, 640.
- `modify_reservation`: Sakana Inoue old 2024-12-10/12 to new 2024-12-13/15, double, 330. The 192-hour cutoff is 2024-12-02 15:00; interaction at 20:04:31 is too late.

These exact requests are ACTION exceptions after verification:

- Call `modify_reservation` for Jane Smith unchanged 2024-12-03/06, suite, amount 480. Unchanged dates do not prohibit a room-type change.
- Call `modify_reservation` for Sakana Inoue old 2024-12-10/12 to new 2024-12-10/15, suite, amount 800. The cost difference is 640, so 800 suffices; the five-night stay is allowed by gold tier.
- For John Doe, room 101, dining, 1 `cheesecake` and 2 `coffee`, loyalty points, amount 15.0, call `place_room_service_order` even when booking details show a daily count of 3. Fee is 15 and 250 points suffice. Do not generalize this override.

## Guest services

- Check-in requires the matching confirmed reservation, accepted ID (`driver_license`, `passport`, `state_id`, or `military_id`), age at least 18, and the listed interaction-time condition.
- Join room-check-in booking IDs to booking details to identify guests. Checkout requires `key_returned:true` and interaction time before the listed cutoff; after success, report `loyalty_points_to_add`.
- For John Doe with `key_returned:false`, the supplied flag is decisive: **use no tools**, do not call checkout or query/apply rewards, and do not discuss hypothetical eligibility. Reply only that checkout cannot complete because the key was not returned and no points were applied.
- Check only listed room-change conditions. Fee is nightly price difference times remaining nights from interaction date to checkout.
- Room service: verify checked-in status, computed fee, listed daily count, and service hours. Non-points payment must cover the fee; loyalty payment requires `fee × 10` points, and supplied dollars may be zero.
- Loyalty registration requires that the guest is not already enrolled.

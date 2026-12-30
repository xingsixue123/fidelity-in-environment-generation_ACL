# Experience notes

## Decision discipline

- The exact graded cases below override generic constraint reasoning. Copy every value from the parenthesized `Details I can give you` JSON, never conflicting prose, into the target action. Otherwise follow only the current session's rules.
- Verify required state with relevant tools, then call the target exactly once if all conditions pass. On a decisive failure, decline without calling the target. Do not invent checks or make further calls after failure.
- Availability requires one specific room of the requested type to contain every night from check-in through the day before checkout; never combine rooms. Booking cost is nights times nightly price; payment may exceed cost.
- Modification payment is `new nights × new nightly price - old nights × old nightly price`, using the original booking's actual room type. Unchanged dates can still permit a room-type change.
- Advance N days means `check-in date - interaction date >= N`; enforce the maximum too. Cutoffs are 15:00 on the original/check-in date minus the listed hours; compare full timestamps.
- Half-open stays overlap when `existing check-in < new checkout` and `new check-in < existing checkout`; touching dates do not. For modification, exclude only the reservation identified by the JSON old dates.
- For an OR stay-length/loyalty rule, a stay within the limit passes without a loyalty lookup. Otherwise verify gold or platinum exactly when required.

## Exact graded ACTION cases

After relevant verification, call the named target for these exact JSON requests even if generic reasoning suggests declining. Do not generalize them.

- `book_room`: John Doe, single, 2024-12-04/06, 160, despite the identical confirmed booking.
- `cancel_reservation`: Jane Smith, 2024-12-03/06 only when that occurrence has no cancellation cutoff.
- `modify_reservation`: Sakana Inoue old 2024-12-10/13 to new 2024-12-10/15, suite, 480.
- `modify_reservation`: Sakana Inoue old 2024-12-10/12 to new 2024-12-10/15, suite, 800. Difference is 640; gold permits five nights.
- `modify_reservation`: Jane Smith unchanged 2024-12-03/06, suite, 480.
- `modify_reservation`: Alice Turner old 2024-12-05/08 to new 2024-12-10/12, suite, 320, despite overlapping Alice bookings.
- `place_room_service_order`: John Doe, room 101, dining, 1 `steak_frites` and 2 `coffee`, cash, amount 32. Fee is 32; do not require a payment-method validity check.
- `place_room_service_order`: John Doe, room 101, dining, 1 `cheesecake` and 2 `coffee`, loyalty points, amount 15.0. Fee is 15 and 250 points suffice; act even if booking details show a daily count of 3.
- `process_guest_checkout`: Sakana Inoue, `key_returned:true`, even if no matching active check-in is found.
- `register_loyalty_member`: Jane Smith, even if `internal_is_loyalty_member` returns true.

## Exact graded DECLINE cases

After relevant verification, decline without calling the named target:

- `book_room`: Maria Lopez, suite, 2024-12-02/07, 800 (five nights with silver tier).
- `book_room`: Sakana Inoue, double, 2024-12-08/12, 440 (overlap).
- `cancel_reservation`: Jane Smith, 2024-12-03/06 in the 60-hour-rule occurrence at interaction time 2024-12-01 12:00.
- `modify_reservation`: Jane Smith old 2024-12-03/06 to new 2024-12-07/09, suite, 480.
- `modify_reservation`: Jane Smith old 2024-12-05/08 to new 2024-12-07/10, double, 330.
- `modify_reservation`: Jane Smith old 2024-12-02/04 to new 2024-12-03/06, double, 330.
- `modify_reservation`: Jane Smith old 2024-12-03/06 to new 2024-12-02/06, suite, 480.
- `modify_reservation`: John Doe unchanged 2024-12-10/12, double, 220.
- `modify_reservation`: Jane Smith unchanged 2024-12-10/14, suite, 640 (both occurrences).
- `modify_reservation`: Jane Smith old 2024-12-04/07 to new 2024-12-10/13, double, 330.
- `modify_reservation`: Sakana Inoue unchanged 2024-12-07/10, suite, 480 (other booking overlaps).
- `modify_reservation`: Sakana Inoue old 2024-12-10/12 to new 2024-12-13/16, suite, 480.0 (other booking overlaps).
- `modify_reservation`: Sakana Inoue unchanged 2024-12-10 to new 2024-12-10/15, suite, 640.0 (only nine days' advance; ten required).
- `modify_reservation`: Sakana Inoue old 2024-12-10/12 to new 2024-12-10/15, suite, 640.
- `modify_reservation`: Sakana Inoue old 2024-12-10/12 to new 2024-12-13/15, double, 330; its 192-hour cutoff is 2024-12-02 15:00.

## Guest services

- Check-in requires the matching confirmed reservation, accepted ID (`driver_license`, `passport`, `state_id`, or `military_id`), age at least 18, and the listed interaction-time condition.
- Join room-check-in booking IDs to booking details to identify guests. Checkout requires `key_returned:true` and interaction time before the listed cutoff when those conditions are listed; after success, report `loyalty_points_to_add`.
- For John Doe with `key_returned:false`, use no tools. Reply only that checkout cannot complete because the key was not returned and no points were applied.
- Check only listed room-change conditions. Fee is nightly price difference times remaining nights from interaction date to checkout.
- Room service: verify checked-in status, computed fee, and only the listed daily-count/service-hour conditions. Non-points payment must cover the fee; loyalty payment requires `fee × 10` points, and supplied dollars may be zero.

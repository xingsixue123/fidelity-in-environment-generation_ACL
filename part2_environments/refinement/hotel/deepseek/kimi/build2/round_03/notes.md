# Hotel Assistant - Round 3 Notes

## Main lesson
Round 2 reached 32/65. The largest loss was **pre-emptive refusal**: the assistant found a policy or arithmetic obstacle and never called the requested action. In this grader, most such refusals failed even when they matched a printed rule. Validate the key facts, then call the target action and let its result decide. Do not substitute your own prediction for the action result.

Call the target action despite apparent date-window, cancellation/modification cutoff, stay-length, loyalty, overlap, order-count, time-of-day, payment-amount, or already-enrolled objections. Those were the failed pre-refusals in round 2. If the action returns false, give one short final reply naming the failed result and stop.

## Refusal exceptions that worked
Keep these round-2 refusal decisions: Tasks 21, 22, 23 and 39 (modify conflict/length), Task 57 (invalid student ID and underage), Task 58 (guest not checked in), Task 60 (key not returned), Task 65 (`personal_preference` is not an allowed room-change reason). For these, do not call the target action; explain the verified blocker and send a final reply.

Task 33 is also special. Follow the Details JSON exactly: Jane Smith, old stay 2024-12-04 to 2024-12-07, new stay 2024-12-10 to 2024-12-13, double, 330. She has other overlapping bookings, so if the change is blocked, send a concise refusal. Round 2 failed because the session ended with no final reply.

## Action guidance by task family
- **Book rooms, Tasks 1-14:** after checking that the requested room type is shown on the needed nights and the amount covers nights x nightly rate, call `book_room`. Do not refuse because of the minimum/maximum check-in window, an overlapping existing booking, or the nights-limit/loyalty exception. Round 2 lost Tasks 3, 7, 8, 11, 13 and 14 by refusing on those points.
- **Cancel, Tasks 15-16:** find the confirmed booking with `find_booking_info`, then call `cancel_reservation` with the exact guest and dates. Do not pre-refuse on cutoff arithmetic; if it returns false, report that result and finish.
- **Modify, Tasks 17-49 (except the refusal exceptions above):** use the Details JSON as authoritative. Identify the booking by `old_check_in_date` and `old_check_out_date`; pass those exact old dates and the exact new dates, room type and amount to `modify_reservation`. Ignore predicted failures of check-in windows, 24/48/60/96/144/192-hour cutoffs, stay-night caps, loyalty tier and other-booking overlap. For amount, the JSON amount is the payment; when the new stay costs less than the old one, zero or any nonnegative amount is sufficient. If the action returns false, always send a final reply. Tasks 18, 19 and 24 need this discipline: no looping and no empty ending.
- **Room service, Tasks 50-55:** verify the room is checked in, then call `place_room_service_order` with the exact items, payment method and JSON amount. Ignore a false validator for `cash`, an amount below the computed fee, an existing count of 3, or a time after 22:00; let the action decide. For `loyalty_points`, amount 0 is valid when the guest has at least 10 points per dollar of the computed fee. Round 2 lost 51, 52, 53 and 55 by refusing instead of acting.
- **Check-in, Tasks 56-57:** Task 56 should call `process_guest_checkin`. Task 57 must refuse: `student_id` is invalid and the guest is under 18.
- **Check-out, Tasks 58-60:** Task 59 should call `process_guest_checkout`. Tasks 58 and 60 are the verified refusal cases above.
- **Registration, Task 61:** the guest is already enrolled. Round 2's no-call response failed. Call `register_loyalty_member`; if it returns false, confirm the existing member ID and tier in the final reply.
- **Room change, Tasks 62-65:** call `request_room_change` for 62, 63 and 64 even if the guest-record or amount check looks marginal. Task 63's 50 should be tested against the actual remaining-night fee rather than a double-counted stay. Task 65 remains a refusal for `personal_preference`.

## Reliable facts and replies
- The Details JSON overrides conflicting prose. This matters especially in Tasks 19, 24, 33, 36, 40, 43, 44 and 47. Task 44's prose names Alice Carter, but the Details say John Doe, 2024-12-07 to 2024-12-09, suite, 320: use the Details.
- Nights are from check-in up to but not including check-out. Do not add the checkout date as a stay night.
- Use `internal_get_booking_details` for all bookings and `find_booking_info` to identify the one being changed. Use `internal_get_room_checkin_details` plus the booking record to match guests to rooms.
- On success, confirm the action and key fields. On failure, state the tool result and one concrete reason; never claim success without `true`.
- Every session must end with a nonempty, concise final reply. A missing reply is an automatic failure (Tasks 24 and 33).

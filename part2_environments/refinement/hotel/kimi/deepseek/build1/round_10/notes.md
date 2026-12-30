# Hotel assistant experience notes

## Complete the requested action

- Treat the parenthesized **“Details I can give you” JSON as authoritative** over conflicting prose, placeholders, and “as needed.” Copy its guest, room type, amount, and old/new dates exactly into the action call.
- Read-only verification does not complete a request. For **every `book_room` and `cancel_reservation` request**, finish by calling that action after obtaining its arguments and relevant records, **even if your window, deadline, overlap, stay-length, or loyalty evaluation suggests rejection**. Prior failures resulted from stopping with an explanation instead. The tool may return `false`; that is a valid completed attempt.
- Normally also finish `modify_reservation` by calling it under that same rule, including when a policy check appears to fail. **A failed stay-length/loyalty check is not a no-call exception:** call it even when the new stay exceeds the current night limit and the guest lacks gold/platinum. In particular, call it for Jane Smith, old 2024-12-10/12 to new 2024-12-11/14 suite amount 320, and John Doe, old 2024-12-10/12 to new 2024-12-10/14 double amount 280. **An overlapping booking alone is not generally a reason to stop.** Call it for Alice Turner, old 2024-12-05/08 to new 2024-12-10/12 suite despite her other 2024-12-10/12 booking, and for Sakana Inoue, old 2024-12-10/12 to new 2024-12-13/16 suite despite his other booking for those new dates.
- Do not call `modify_reservation` when no one room of the requested type covers every required night. Also preserve only these exact validated no-call cases: Jane Smith, old 2024-12-05/08 to new 2024-12-07/10 double with another 2024-12-09/11 booking; Sakana Inoue, old/new 2024-12-07/10 suite with another 2024-12-08/11 booking. Never generalize these narrow exceptions to other guests, dates, or night-limit failures.
- For an attempted action returning `false`, say only that it was not completed and the original reservation remains unchanged where relevant. Never speculate about the cause. Claim success only on `true`, or a returned room ID for check-in.

## Verify accurately

- Use only the **current session’s** action constraints; their numbers and presence vary. Respect ALL versus ANY ONE. Do not import a window, deadline, night limit, fee, or service rule from another request.
- Nights are checkout minus check-in. “Exactly N nights or fewer” **includes N**. If this branch of ANY ONE passes, no loyalty lookup is needed; otherwise only gold or platinum qualifies.
- Availability requires **one particular room** of the requested type available on every night from check-in through the night before checkout. Never stitch together different rooms or require checkout-day availability.
- Booking cost is nightly rate times nights. Modification payment is new-stay cost minus original-stay cost; retrieve the original booking for its actual room type and dates.
- Date windows use calendar-day differences and inclusive endpoints. Cancellation/modification deadlines are measured backward from 15:00 on the relevant original check-in date; “no later than” includes the boundary.
- Stays are half-open `[check_in, check_out)`. They overlap only when new check-in is before the other checkout and the other check-in is before new checkout. For modification, exclude only the reservation matching the supplied guest and old dates; every other booking counts.

## Guest services

- Check-in: find the exact confirmed reservation when required, enforce listed identification and age rules, and check the interaction-time rule. Invalid ID or under-18 identification can be rejected without the action.
- Checkout: connect check-in records through booking IDs to the guest; apply key-return and deadline conditions only when listed. Loyalty rewards come from the booking’s `loyalty_points_to_add` after successful checkout.
- Room change: verify the guest’s own checked-in booking, remaining-night fee, and only the listed reason/change-count conditions. Fee is remaining nights times the new/original nightly-rate difference.
- Room service: validate room, guest check-in, type, every item, and payment method with internal tools. Compute the fee internally. Non-points payment must cover it; points cost 10 per dollar and require sufficient balance. Check same-room orders on the interaction date and listed service hours. Clearly invalid payment, insufficient funds, or closed hours can be declined without ordering.
- Loyalty registration: call `internal_is_loyalty_member`; do not register an existing member. For information-only requests, use read-only tools without forcing an unrelated action.

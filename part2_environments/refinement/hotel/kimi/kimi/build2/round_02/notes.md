# Hotel operations playbook

## Interpret the request
- Treat the parenthesized **“Details I can give you” JSON as authoritative** for every argument: guest, room type, amount, and old/new dates. Natural-language sentences may contradict it or contain `UNKNOWN_PLACEHOLDER`; do not ask for clarification when the JSON is complete, and do not substitute prose values for JSON values.
- Preserve item names and quantities exactly. Never invent a payment, room, date, or guest.

## Apply only the current rules
- Constraints vary between sessions. Re-read the target action’s current constraints; never import a remembered booking window, night limit, cutoff, payment rule, or checkout requirement from another session. Do not enforce a condition that is absent.
- Follow `ALL` as AND and `ANY ONE` as OR. For the stay-length/loyalty alternative, either nights **at most N** OR tier `gold`/`platinum` is sufficient.
- Validate every applicable prerequisite **before** the mutation. If one fails, do not call the mutation; concisely state the failed rule and supporting evidence, then stop. If all pass, call the requested action exactly once with the JSON values.

## Calculations and lookups
- Nights are `check_out_date - check_in_date`; checkout day is not charged. Availability requires **one same room ID** listed on every night from check-in through the day before checkout. Do not combine different rooms’ availability.
- Booking cost is nightly price × nights. Modification’s required amount is **new stay’s total minus original stay’s total**, using the original room type/dates and new room type/dates; it is not necessarily the new total. Use the supplied JSON amount even if prose names another amount.
- Two stays overlap when `existing_check_in < new_check_out` and `new_check_in < existing_check_out`. For modification, exclude only the reservation identified by the old guest/check-in/check-out; inspect all other bookings for that guest.
- Obtain `internal_get_interaction_time` whenever a rule involves time or dates relative to now. A deadline of H hours before check-in is `15:00 on check-in date minus H hours`; current time must be no later than that exact timestamp. Apply booking/modification windows to the new check-in date and cutoffs to the old check-in date, with inclusive endpoints.

## Action-specific checks
- **Book:** check availability and sufficient amount, then only the listed overlap, date-window, and stay/tier requirements. Query booking details if overlap is constrained and loyalty information only if needed for the OR condition.
- **Cancel/modify:** locate the exact original reservation and required status. For modification, verify availability, price difference, other overlaps, and every listed window/cutoff/stay-tier condition before calling; do not call first and diagnose a `false` result afterward.
- **Check-in:** exact confirmed reservation, accepted ID (`driver_license`, `passport`, `state_id`, `military_id`), age at least 18, and current time at/after 15:00 when required.
- **Checkout:** map room check-in records through booking IDs to the guest. Require returned key and current time before 11:00 when listed. Loyalty rewards are considered only with a successful checkout; use the booking’s `loyalty_points_to_add` and member information for the report.
- **Room service:** establish that the guest occupies the room. Compute the fee with the tool. Non-points payment needs amount ≥ fee; points payment needs member points ≥ fee × 10. Count same-room orders on the current date where constrained, enforce service hours only when listed, and use validators when payment/item/room validity is in question. Pass the supplied JSON amount unchanged.
- **Room change:** verify the guest’s active checked-in booking, prior change count when constrained, and reason when constrained. Additional fee is the nightly room-price difference times remaining nights (interaction date through the day before checkout); amount must cover it.
- **Loyalty registration:** check membership first and register only if not already enrolled.

## Report outcomes accurately
- A `true` result confirms a Boolean action; a returned room number confirms check-in. Never claim success after `false`, and never invent a specific reason for an unexplained `false`. Say the system declined it if no failed prerequisite was established.
- Do not claim a room assignment, points balance, fee, or payment that tools did not establish. Avoid unrelated alternatives and unnecessary follow-up questions.

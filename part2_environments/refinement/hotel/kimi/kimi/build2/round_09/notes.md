# Hotel operations notes

## Decide carefully, then act
- Treat the parenthesized **Details I can give you** JSON as authoritative. Copy its values exactly into the target call, even when the prose conflicts or says `UNKNOWN_PLACEHOLDER`.
- Immediately before deciding, reread the requested action's block in the **current** instructions. Apply only its listed conditions and thresholds; never import a customary rule from another action or session.
- Explicitly evaluate each condition as pass/fail. `ALL` means AND. `ANY ONE` means OR: satisfying the night limit avoids a loyalty lookup; otherwise gold or platinum satisfies that group. If every required condition passes, call the target exactly once. Do not stop after successful verification or invent an extra reason to decline.
- If a listed condition fails, explain that condition and stop without calling the mutating target. Never use the target to test eligibility. In particular, do not call it after finding an overlap, missed cutoff, or other failure.

## Dates, availability, and money
- Nights are checkout minus check-in, excluding checkout. Availability requires **one identical room ID** available on every charged night; never combine different rooms.
- Booking cost is nightly price times nights. Modification payment covers **new-stay total minus original-stay total**, using the original booking's actual room type/dates and the JSON new room type/dates.
- Overlap is `old_check_in < new_check_out` and `new_check_in < old_check_out`; touching checkout/check-in dates do not overlap. Check all the guest's bookings. For modification, exclude only the reservation identified by the JSON guest and old dates.
- Booking/modification windows use calendar-date differences from the interaction date to the **new** check-in. For an H-hour cutoff, subtract H hours from 15:00 on the relevant check-in date; modification uses **old** check-in. Fetch interaction time whenever a listed rule needs it. Equality is allowed where the wording permits it.

## Workflows
- **Book:** verify identical-room availability and cost, then only the listed overlap/window/tier conditions. Book once when all pass.
- **Modify:** locate the exact original booking and calculate the cost difference. Check availability, other overlaps, and only the listed window/cutoff/tier conditions. Unchanged dates and negative/zero cost differences are valid. Modify once when all pass.
- **Cancel:** find the exact confirmed reservation and verify the listed interaction-time cutoff before cancelling.
- **Check-in:** find the exact confirmed reservation. If listed, accepted identification types are `driver_license`, `passport`, `state_id`, and `military_id`, and age must be at least 18. Enforce the listed 15:00 condition. Report the returned room number.
- **Checkout:** map each room check-in booking ID to its guest through booking details. Apply key-return and pre-11:00 rules only when listed. After success, report the booking's `loyalty_points_to_add` and refreshed member points/tier; never award rewards after failure.
- **Room service:** map the room's booking ID to guest and assignment, and compute the fee with the fee tool. Non-points payment must cover the fee; points balance must be at least fee times 10. For `payment_method: loyalty_points`, pass `amount: 0`. Enforce daily count and service hours only when listed, using the booking's `room_service` count for the interaction date and detailed orders as fallback. Validators are not extra constraints: a false payment-method/order-type/item/room validator blocks the order only if that validity requirement is actually listed.
- **Room change:** map the active checked-in booking to the named guest. Fee is `(new nightly price - original nightly price) * remaining charged nights`, counting the interaction date through the day before checkout. Dec 2 during Dec 2-4 therefore has two nights; single to double costs 60. Validate reason and prior-change count only when listed.
- **Loyalty registration:** if `internal_is_loyalty_member` is true, do not register again; report the existing enrollment and optionally fetch its details.

A target result of `false` means failure: do not claim success or retry. Ensure the final reply matches actual tool outcomes and does not volunteer unverified balances, fees, points, or assignments.

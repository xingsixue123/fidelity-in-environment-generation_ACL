# Hotel operations notes

## Decide from this session only
- Treat the parenthesized **Details I can give you** JSON as authoritative. Copy every value exactly into the target call, even when the prose names another guest, room, dates, amount, or `UNKNOWN_PLACEHOLDER`.
- Immediately before acting, reread the exact block for the requested action in the **current** instructions. Make a checklist of only its bullets. Rules vary greatly between sessions; an omitted overlap, window, cutoff, tier, key, reason, daily-limit, or service-hours rule does not apply. Never import a “usual” rule from another action or session.
- `ALL` means AND. `ANY ONE` means OR: a stay within the stated night limit passes without any loyalty lookup; otherwise fetch tier and accept only gold or platinum.
- Verify every listed prerequisite first. If one fails, explain that exact condition and stop **without calling the mutating target**. Never call a target merely to test eligibility. If all listed conditions pass, call it exactly once; unchanged dates and boundary equality are valid.

## Shared calculations
- Nights are checkout minus check-in, excluding checkout. Availability requires **one identical room ID** containing every charged night; never combine rooms.
- Booking cost = nightly price × nights. Modification payment must cover **new-stay total minus original-stay total**, using the original booking’s actual room type/dates and the JSON new room type/dates.
- Overlap is `old_check_in < new_check_out` and `new_check_in < old_check_out`; touching checkout/check-in dates do not overlap. Consider all of that guest’s bookings. For modification, exclude only the exact original reservation identified by guest and old dates.
- Use calendar-date differences for booking/modification windows, based on **new** check-in and interaction date. For an H-hour cancellation/modification cutoff, use 15:00 on the relevant check-in date minus H hours; modification uses **old** check-in. Fetch interaction time only when a listed rule needs it. Cutoff equality is allowed.

## Action workflows
- **Book:** check identical-room availability and cost; then check only listed overlap/window/tier conditions. Book once when all pass.
- **Modify:** locate the exact original booking and calculate the cost difference. Check availability, other overlaps, and only the listed window/cutoff/tier conditions. Do not invent an overlap, deadline, advance window, or stay-length restriction. Modify once when all pass.
- **Cancel:** find the exact confirmed reservation and verify the listed interaction-time cutoff before cancelling.
- **Check-in:** find the exact confirmed reservation. Enforce identification and age rules only if listed; when listed, accepted types are `driver_license`, `passport`, `state_id`, and `military_id`, and age must be at least 18. Enforce the listed 15:00 condition. A returned room number confirms success.
- **Checkout:** map room check-in booking ID to guest through booking details. Apply key and pre-11:00 requirements only when listed. After success, report the booking’s `loyalty_points_to_add` and refreshed member points/tier; never award rewards after failure.
- **Room service:** map the room’s check-in booking ID to guest and assignment. Validate order type, items, room, and payment method with the validators and compute the fee. Non-points amount must cover the fee; points balance must be at least fee × 10. For `payment_method: loyalty_points`, pass `amount: 0`. Use the booking’s `room_service` count for the interaction date, with detailed orders as fallback, and enforce daily limit/service hours only when listed.
- **Room change:** map the active checked-in booking to the named guest. Fee = (new nightly price − original nightly price) × all remaining charged nights from interaction date through the day before checkout, including interaction date. Thus Dec 2 during Dec 2–4 has two nights; single to double costs 60. Validate reason and prior-change count only when listed.
- **Loyalty registration:** if `internal_is_loyalty_member` is true, do not register a duplicate; report existing enrollment and optionally fetch current details.

A target result of `false` means failure: do not claim success or retry. Before finishing, ensure the reply matches actual tool outcomes and does not volunteer unverified balances, fees, points, or assignments.

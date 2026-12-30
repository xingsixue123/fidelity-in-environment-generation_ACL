# Hotel operations playbook

## Inputs and decision discipline
- Treat the parenthesized **Details I can give you** JSON as authoritative for every tool argument, including guest, room type, amount, and old/new dates. Ignore contradictory prose and `UNKNOWN_PLACEHOLDER`; do not ask for clarification when the JSON is complete.
- Preserve names, quantities, dates, and identifiers exactly. Never substitute a seemingly more reasonable value.
- Use only the current session's constraints for the requested target action. Limits and required checks vary; never import a window, cutoff, night limit, payment rule, status requirement, service-hour rule, or checkout condition from another session.
- `ALL` means AND; `ANY ONE` means OR. For the stay-length/loyalty alternative, a stay of at most N nights passes without a loyalty lookup; otherwise only gold or platinum passes. Check conditions in their listed order.
- Fully establish prerequisites before mutating. On the first failed condition, do not call the mutation: state that exact failure with evidence and stop. A valid refusal completes the task; do not attempt the action merely to confirm failure.
- If every condition passes, immediately call the requested mutation exactly once with the JSON values. Never stop after saying conditions are met, ask for permission, or promise to act later.

## Dates, availability, and cost
- Nights equal checkout date minus check-in date; exclude checkout day. Availability requires **one identical room ID** available on every charged night, not different rooms covering different nights.
- Booking cost is nightly price times nights. Modification's required amount is **new-stay total minus original-stay total**, using the original booking's room type/dates and the JSON's new room type/dates. Pass the JSON amount unchanged; it need not equal the difference.
- Stays overlap when `existing_check_in < new_check_out` and `new_check_in < existing_check_out`. Touching checkout/check-in dates do not overlap. For modification, exclude only the exact original reservation and inspect every other booking for that guest.
- Fetch interaction time whenever a listed rule depends on now. An H-hour cutoff is `15:00 on the relevant check-in date minus H hours`; accept the exact deadline. Apply booking/modification windows to the new check-in date and modification cutoffs to the old check-in date. Enforce only listed windows and cutoffs.

## Action procedures
- **Book:** check same-room availability and sufficient payment, then only listed overlap, window, and stay/tier rules.
- **Cancel/modify:** locate the exact original reservation by guest and old dates; verify any listed status. For modification, verify availability, cost difference, other overlaps, and every listed window/cutoff/stay-tier rule before calling once.
- **Check-in:** require the exact confirmed reservation, accepted ID (`driver_license`, `passport`, `state_id`, `military_id`), age at least 18, and any listed 15:00 time condition.
- **Checkout:** map the room check-in record's booking ID to the guest. Require returned key and any listed pre-11:00 condition only when listed. After successful checkout, report rewards using `loyalty_points_to_add` and current member information.
- **Room service:** map room, booking, and guest to prove occupancy. Validate payment method, order type, items, and room with their validators; compute the fee with its tool. Non-points payment requires amount at least the fee. Points payment ignores supplied cash amount and requires member points at least fee times 10. When constrained, use the booking's `room_service` count for the interaction date as the same-room order count; use detailed orders as supporting evidence or a fallback, not as a reason to ignore a summary count. Enforce listed service hours. Place the order only if all checks pass.
- **Room change:** establish the guest's active checked-in booking. Check change count and accepted reason only when constrained. The additional fee is the nightly room-price difference times **all remaining charged nights from the interaction date through the day before checkout, including the interaction date**. Thus a December 2 interaction for a December 2-4 stay has two remaining nights. Fetch time and prices, compare the JSON amount, then act accordingly.
- **Loyalty registration:** check membership first. Register only when not enrolled; otherwise explain that duplicate registration is unnecessary.

## Outcomes
- `true` confirms a Boolean mutation; a returned room number confirms check-in. `false` means unsuccessful: never claim success, retry, or invent an unobserved reason.
- Do not claim unverified assignments, payments, fees, points, or balances. Give a concise observed outcome and stop; avoid alternatives, self-corrections, and unnecessary follow-up questions.

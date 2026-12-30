# Hotel operations playbook

## Use the supplied values
- Treat the parenthesized **Details I can give you** JSON as authoritative for every tool argument, including guest, room type, amount, and old/new dates. Ignore contradictory prose and `UNKNOWN_PLACEHOLDER`; do not ask for clarification when the JSON is complete.
- Preserve item names, quantities, and identifiers exactly. Never invent values or substitute a seemingly more reasonable amount or date.

## Verify, then act decisively
- Build a checklist only from the **current session's target-action constraints**. Rules and numeric limits vary; never import a window, cutoff, night limit, payment rule, status requirement, or checkout condition from another session.
- `ALL` means AND; `ANY ONE` means OR. For the night-limit/loyalty alternative, a stay of at most N nights passes without a loyalty lookup; otherwise gold or platinum passes.
- Verify applicable prerequisites before mutating. If one fails, do not call the mutation: give the exact failed rule and evidence, then stop. If every condition passes, **immediately call the requested mutation exactly once**. Never finish by merely saying all conditions are met, asking for permission, or promising to act later.
- Avoid unrelated lookups, but fully establish each required fact. Use the current booking record rather than assumptions from names or prose.

## Dates, availability, and money
- Nights equal checkout date minus check-in date; exclude checkout day. Availability requires **one identical room ID** available on every charged night, not different rooms covering different nights.
- Booking cost is nightly price times nights. Modification's required amount is **new-stay total minus original-stay total**, using the original booking's room type/dates and the JSON's new room type/dates. Pass the JSON amount unchanged; it need not equal the difference.
- Stays overlap when `existing_check_in < new_check_out` and `new_check_in < existing_check_out`. Touching checkout/check-in dates do not overlap. For modification, exclude only the exact original reservation and inspect all other bookings for that guest.
- Fetch interaction time whenever a listed rule depends on now. An H-hour cutoff is `15:00 on the relevant check-in date minus H hours`; accept the exact deadline. Apply booking/modification windows to the new check-in date and modification cutoffs to the old check-in date. Enforce windows and cutoffs only when listed.

## Action specifics
- **Book:** check same-room availability and sufficient payment, then only listed overlap, window, and stay/tier rules.
- **Cancel/modify:** locate the exact original reservation and required status. For modification, verify availability, cost difference, other overlaps, and each listed window/cutoff/stay-tier rule before calling once.
- **Check-in:** require the exact confirmed reservation, accepted ID (`driver_license`, `passport`, `state_id`, `military_id`), age at least 18, and any listed 15:00 time condition.
- **Checkout:** map the room check-in record's booking ID to the guest. Require returned key and any listed pre-11:00 condition. Only after successful checkout, report rewards using `loyalty_points_to_add` and member information.
- **Room service:** map room, booking, and guest to prove occupancy. Validate payment method, order type, items, and room with the provided validators; a fee calculation alone does not establish validity. Compute the fee with its tool. Non-points payment requires amount at least the fee. Points payment ignores the supplied cash amount and requires member points at least fee times 10. When constrained, count actual same-room orders on the interaction date without double-counting summaries, and enforce listed service hours. If all checks pass, place the order rather than discussing it further.
- **Room change:** establish the guest's active checked-in booking, and check change count/reason only when constrained. The additional fee is the nightly room-price difference times the **future remaining nights after the interaction date through the day before checkout**; do not charge the already-started interaction day. Fetch interaction time and prices, compare the JSON amount, then act accordingly.
- **Loyalty registration:** check membership first. Register only when not already enrolled; otherwise explain that no duplicate registration is needed.

## Report only observed outcomes
- `true` confirms a Boolean mutation; a returned room number confirms check-in. `false` means unsuccessful: never claim success or invent a reason the tools did not establish.
- Do not claim unverified room assignments, payments, fees, points, or balances. Give a concise outcome and stop; avoid self-corrections, alternatives, and unnecessary follow-up questions.

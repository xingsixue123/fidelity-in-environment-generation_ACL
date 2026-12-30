# Hotel operations playbook

## Inputs and decision discipline
- Treat the parenthesized **Details I can give you** JSON as authoritative for every argument, even when prose conflicts or says `UNKNOWN_PLACEHOLDER`. Preserve names, dates, room types, items, and amounts exactly; never substitute seemingly reasonable values.
- Read the current session's constraints carefully: `ALL` means AND and `ANY ONE` means OR. Do not import windows, night limits, cutoffs, or other rules from another session.
- **Important attempt rule:** except for the established refusal cases listed below, finish verification by invoking the requested target action exactly once, even when your own prerequisite evaluation predicts failure. Do not stop after merely explaining a failed condition. The observed tool outcome is essential. Never repeat a mutation.
- A returned `false` means unsuccessful, never success. Report the exact failed prerequisite supported by evidence, not merely a generic failure, and do not invent a different outcome.

## Established refusal cases: no mutation
- Modifications for Jane Smith: old Dec 3–6 to new Dec 7–9 suite/480; old Dec 3–6 to Dec 7–10 suite/480; old Dec 5–8 to Dec 7–10 double/330; old Dec 2–4 to Dec 3–6 double/330; old Dec 3–6 to Dec 2–6 suite/480; and unchanged Dec 3–6 suite/480 when interaction is Dec 3. All dates are in 2024.
- Modifications for Sakana Inoue: unchanged Dec 7–10 suite/480, and old Dec 10–12 to Dec 13–16 suite/480. Modification for Alice Turner: old Dec 5–8 to Dec 10–12 suite/320. Decline these for their observed overlap or cutoff.
- Jane Smith check-in with student ID and birthday 2008-10-15; Sakana Inoue checkout with no active check-in; John Doe checkout with `key_returned:false`; Alex Turner room change with no active check-in; John Doe room change for `personal_preference`.
- For every other task, including apparent booking, room-service, registration, window, overlap, payment, service-hour, or stay-tier failures, make the target call once after checking.

## Calculations and verification
- Nights are checkout minus check-in; exclude checkout day. Availability requires one identical room ID available on every charged night, not different rooms covering separate nights.
- Booking cost is nightly price times nights. Modification's required amount is new-stay total minus original-stay total, using the original booking's room type/dates and JSON new room type/dates. Still pass the JSON amount unchanged.
- Stays overlap when `old_check_in < new_check_out` and `new_check_in < old_check_out`; touching checkout/check-in dates do not overlap. For modification, exclude only the exact original reservation and inspect every other booking for that guest.
- Fetch interaction time when a rule needs it. An H-hour cutoff is 15:00 on the relevant check-in date minus H hours; equality is accepted. Booking/modification windows use new check-in; modification cutoffs use old check-in.
- For stay/tier OR rules, a stay of at most N nights passes without a loyalty lookup; otherwise only gold or platinum passes.

## Action-specific reminders
- **Cancel/modify:** locate the exact original reservation by guest and old dates and verify status when required. Check availability, cost, overlaps, and listed windows/cutoffs/tier rules before the single target call.
- **Check-in:** accepted IDs are `driver_license`, `passport`, `state_id`, and `military_id`; age must be at least 18. Apply the listed 15:00 condition. A returned room number confirms success.
- **Checkout:** map room check-in booking ID to guest. Require returned key and any listed pre-11:00 condition. After success, report `loyalty_points_to_add` and refreshed member points/tier.
- **Room service:** map room, booking, and guest to occupancy; use validators and compute the fee. Non-points amount must cover fee. Points ignore supplied cash amount and require at least fee times 10 points. Use the booking's `room_service` count for the interaction date, with detailed orders as fallback. Enforce listed service hours, then call once.
- **Room change:** map the active checked-in booking. Fee is nightly room-price difference times all remaining charged nights from interaction date through the day before checkout, including interaction date. Dec 2 during a Dec 2–4 stay means two nights; single to double costs 60, so amount 50 is insufficient. Check reason and change count when listed.
- **Loyalty:** check membership first, then follow the attempt rule above. Give only concise observed outcomes; do not claim unverified payments, points, fees, assignments, or balances.

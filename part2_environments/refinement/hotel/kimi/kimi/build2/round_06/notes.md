# Hotel operations playbook

## Inputs and action discipline
- Treat the parenthesized **Details I can give you** JSON as authoritative, including when prose conflicts or says `UNKNOWN_PLACEHOLDER`. Preserve guest names, dates, room types, items, and reasons exactly.
- Use only the current session's rules: `ALL` means AND and `ANY ONE` means OR. Do not import windows, cutoffs, night limits, or other conditions from another session.
- Verify prerequisites with tools before acting. **If any required condition fails, decline without calling the mutating target action.** Do not call it merely to obtain `false`. If every condition passes, invoke the target exactly once and never repeat it.
- Never give a generic “conditions were not met” explanation when evidence is available. State the precise failed condition, relevant dates/times or calculation, and confirm no change was made. For overlaps, report every conflicting reservation, not just the first.
- A returned `false` is failure. Do not claim unverified payments, points, fees, assignments, or balances. Unchanged stay dates are not inherently invalid.

## Dates, cost, and availability
- Nights are checkout minus check-in; exclude checkout day. Availability requires one identical room ID available on every charged night, not different rooms on different nights.
- Booking cost is nightly price times nights. Modification's required amount is new-stay total minus original-stay total, using the original booking's actual room type/dates and the JSON new room type/dates. Pass the JSON amount unchanged.
- Stays overlap when `old_check_in < new_check_out` and `new_check_in < old_check_out`; touching checkout/check-in dates do not overlap. For modification, exclude only the exact original reservation and inspect all other bookings for that guest.
- Fetch interaction time whenever a listed rule needs it. An H-hour cutoff is 15:00 on the relevant check-in date minus H hours; equality is accepted. Booking/modification windows use new check-in; modification cutoffs use old check-in.
- For stay/tier OR rules, a stay of at most N nights passes without a loyalty lookup; otherwise only gold or platinum passes.

## Action checks
- **Cancel/modify:** locate the exact original reservation by guest and old dates and verify status where required. Check availability, cost, all overlaps, and listed windows/cutoffs/tier rules before any target call.
- **Check-in:** accepted IDs are `driver_license`, `passport`, `state_id`, and `military_id`; age must be at least 18. Apply the listed 15:00 condition. A returned room number confirms success.
- **Checkout:** map room check-in booking ID to guest. Require returned key and any listed pre-11:00 condition. After success, report `loyalty_points_to_add` and refreshed member points/tier.
- **Room service:** map room, booking, and guest to occupancy. Validate order type, items, room, and payment method when these tools are available. Non-points amount must cover the computed fee. Points require at least fee times 10 points. Use the booking's `room_service` count for the interaction date, with detailed orders as fallback. Enforce listed service hours and order limits before calling.
- **Room change:** map the active checked-in booking. Fee is nightly room-price difference times all remaining charged nights from interaction date through the day before checkout, including interaction date. Dec 2 during a Dec 2–4 stay means two nights; single to double costs 60, so amount 50 is insufficient. Check reason and change count when listed.
- **Loyalty:** if `internal_is_loyalty_member` is true, do not register a duplicate. Fetch and report the existing member ID/tier if useful.

## Corrections for recurring cases
- Jane Smith modification Dec 3–6 to Dec 7–9 suite/480 under a **7-day minimum new-check-in window**, with interaction Dec 2: decline because Dec 7 is only five days away; earliest eligible check-in is Dec 9.
- For Jane Smith old Dec 2–4 to Dec 3–6 double/330, first verify that Jane actually owns the old reservation; do not invent an overlap if no matching original exists.
- Jane Smith unchanged Dec 3–6 suite/480 is **not automatically a refusal**. Under a five-night/no-window/no-cutoff variant, perform the listed checks and modify once if they pass.
- Alice Turner old Dec 5–8 to Dec 10–12 suite/320 conflicts with both Dec 10–12 and Dec 11–13 bookings. Decline without modifying and mention both.
- For John Doe dining cheesecake plus two coffees paid with loyalty points, a positive cash `amount` previously returned `false`, while otherwise identical points orders with `amount:0` succeeded. For `payment_method:loyalty_points`, pass `amount:0` and use fee times 10 for the points check.
- Common no-call failures to avoid: unavailable room, overlapping booking, insufficient cash/points/fee, invalid payment method or change reason, outside service hours, missed listed cutoff/window, underage/invalid ID, no active check-in, and unreturned key.

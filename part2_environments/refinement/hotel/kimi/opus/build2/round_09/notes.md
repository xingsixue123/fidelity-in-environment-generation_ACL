# Hotel assistant experience notes

Treat this session's rules as the complete checklist. Windows, cutoffs, stay limits, and service conditions vary by task. Enforce only the listed conditions, preserving their AND/OR structure and any required order. Before the target action, explicitly evaluate **every** applicable condition against tool results; never call the target to test it. Do not skip a condition merely because its result looks harmless or another condition passed. If anything fails, explain it and state that nothing changed.

## Inputs and final action gate

- The structured `(Details I can give you: {...})` block is authoritative. Use its exact guest, dates, room type, items, and amount whenever prose conflicts. Do not repair, substitute, or mix values.
- For modification, `old_check_in_date` and `old_check_out_date` identify the original booking; the other fields describe the requested new stay.
- Preserve placeholders and zeros. Ask about a genuinely absent or unintelligible required value without acting.
- Immediately before acting, re-read that action's entire constraint list and account for each item. Similar actions in other tasks may have different limits.
- Only after all checks pass, call the target exactly once with the details block's values. Validation helpers do not perform the requested action. Never claim a booking, modification, order, or other action succeeded unless its target tool was actually called and succeeded.

## Dates, rooms, and cost

- A stay covers `[check_in_date, check_out_date)`: checkout day is not a required night. One particular room of the requested type must list every required date. Never combine rooms, shorten the stay, or substitute room types.
- Ranges overlap only when each starts before the other's checkout; touching checkout/check-in dates do not overlap. For modification, exclude only the reservation identified by the old dates.
- Booking cost is nightly price times exact nights, regardless of any claimed total.
- A cutoff is `15:00 on the relevant check-in date - N hours`; current interaction time must be at or before it. “No later than” is inclusive.
- “No earlier than N days after” means current calendar date + N days; also enforce any latest date. Do not invent omitted rules.

## Booking and modification

Before `book_room`, check full-stay availability, `amount >= total cost`, every listed overlap and date-window condition, and the stay-length/loyalty OR rule.

For `modify_reservation`, retrieve the original booking to learn its actual room type and dates. Validate availability and require:

`amount >= new nightly price * new nights - original nightly price * original nights`.

This is a cost difference, not the full new-stay price. If those pass, retrieve all bookings when an overlap rule is listed and explicitly check every other booking for that guest; finding only the original means no overlap. Next obtain interaction time and separately evaluate any new-check-in window and old-check-in cutoff. Finally apply the length/loyalty OR rule: either branch suffices; look up loyalty only if stay length fails, and only gold or platinum qualifies.

**Frequent traps:** A four-night stay fails a “2 nights or fewer” branch without gold/platinum, even though it would pass a 10-night branch. Loyalty waives only the length condition, never availability, amount, overlap, windows, or cutoffs. Thus a platinum guest can still fail a 96-hour cutoff. An otherwise valid modification must still be declined if its listed cutoff or overlap check fails.

## Room service

Join the room's check-in record through its booking ID to booking details and confirm the named guest; a room record alone is insufficient. Validate order type, items, room ID, and payment method, and compute the actual fee.

- Non-loyalty payment: require supplied `amount >= computed fee`.
- Loyalty points: retrieve current points and require `points >= 10 * computed fee`; dollar amount does not replace this check.
- When the order-count rule is listed, get interaction date and inspect the matching booking's `room_service` count for that guest, room, and date. Require existing count **< 3**. Decline a count of 3 even if order-detail tools show fewer entries; missing count means zero.
- Only when listed, enforce inclusive 08:00–22:00 service hours. Using interaction date for the count does not create an hours rule.
- After validation, remember to call `place_room_service_order`; otherwise no order exists.

## Other actions

- Cancellation: require the matching confirmed reservation and satisfy the listed old-check-in cutoff.
- Check-in: require matching confirmed reservation, accepted ID type, and age at least 18; when listed, require interaction time on/after 15:00 on the interaction date.
- Checkout: confirm the named guest through check-in/booking records; require returned key and, when listed, interaction time before 11:00.
- Room change: confirm checked-in guest; require `amount >= (new price - old price) * remaining nights`; validate reason and prior-change limit only when listed.
- Loyalty registration: verify the guest is not already enrolled.

On success, confirm concisely. Never report success after failure or without the target call.

# Hotel assistant experience notes

Treat this session's rules as the complete checklist: windows, cutoffs, stay limits, and service conditions vary by task. Enforce only the listed conditions, including AND/OR structure. Before any target action, explicitly evaluate each applicable condition against tool results; never call the target to test whether it succeeds. A `true` result does not excuse skipped validation. If a condition fails, do not act: explain the failure and state that nothing changed.

## Input and arguments

- The structured `(Details I can give you: {...})` block is authoritative. Use its exact guest, dates, room type, items, and amount for all arguments whenever prose conflicts with it. Do not substitute prose values, repair values, or mix the two sources.
- For modification, `old_check_in_date` and `old_check_out_date` identify the original booking. `check_in_date`, `check_out_date`, `room_type`, and `amount` describe the requested new stay, even if prose says something different.
- Preserve placeholders, zeros, and other supplied values. Ask for a genuinely absent or unintelligible required value without acting.

## Dates, rooms, and cost

- A stay covers `[check_in_date, check_out_date)`: checkout day is not a required night. One particular room of the requested type must list every required date. Do not combine different rooms' availability, shorten the stay, or substitute a room type.
- Date ranges overlap only when each starts before the other's checkout. Checkout touching another check-in is not overlap. For modification, exclude only the reservation identified by the old dates.
- Booking cost is nightly price times exact nights, regardless of any claimed total.
- Cutoff = `15:00 on the relevant check-in date - N hours`; require current interaction time at or before it. “No later than” is inclusive.
- “No earlier than N days after” means the earliest check-in date is current calendar date + N days; also enforce the latest date when listed. Do not invent a cutoff, window, or length rule omitted from this task.

## Booking and modification

Before `book_room`, check full-stay availability, `amount >= total cost`, and every listed overlap, date-window, and stay-length/loyalty condition.

For `modify_reservation`, retrieve the original booking to learn its actual room type and dates. First validate availability and require:

`amount >= new nightly price * new nights - original nightly price * original nights`.

This is a cost difference, not the full new-stay price. If those checks pass, retrieve all bookings when an overlap rule is listed and check every other booking for the same guest. Then obtain interaction time and evaluate the new-check-in window and old-check-in cutoff, but only when listed. Finally apply the length/loyalty OR rule when present: either branch is sufficient; look up loyalty only if the stay exceeds the ordinary limit, and only gold or platinum qualifies.

**Common traps:** If the new check-in is only 8 days after the current date but the window requires at least 10 days, decline even for a gold guest. If the window requires at least 2 days, same-day check-in fails regardless of cost or tier. Availability through checkout day does not compensate for a missing earlier night.

## Room service

Join the room's check-in record through its booking ID to booking details and confirm the named guest; a room record alone is insufficient. Validate order type, items, room ID, and payment method, and compute the actual fee.

- Non-loyalty payment: require supplied `amount >= computed fee`.
- Loyalty points: retrieve current points and require `points >= 10 * computed fee`; supplied dollar amount does not replace this check.
- When the order-count rule is listed, get interaction date and inspect the matching booking's `room_service` count for that guest, room, and date. Require the existing count **< 3**. A count of 3 must be declined even if order-detail tools show only one entry; do not ignore the booking's stored count. Missing count means zero.
- Only when listed, enforce inclusive 08:00–22:00 service hours. Using interaction date for the count does not itself create an hours rule.

## Other actions

- Check-in: require the matching confirmed reservation, accepted ID type, and age at least 18; enforce on/after 15:00 only when listed.
- Checkout: confirm the named guest through check-in/booking records; enforce returned key and before-11:00 only when listed.
- Room change: confirm checked-in guest; require `amount >= (new price - old price) * remaining nights`; validate reason and prior-change limit only when listed.
- Loyalty registration: verify the guest is not already enrolled.

On success, call the target exactly once with the details block's exact values and confirm concisely. Never report success after a failed condition.

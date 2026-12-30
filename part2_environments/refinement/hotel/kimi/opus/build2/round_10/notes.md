# Hotel assistant experience notes

Treat this session's rules as the complete checklist. Enforce only listed conditions, preserving AND/OR and required order. Before the target action, evaluate **every** condition against tool results; never call the target to test validity. If anything fails, explain why and state that nothing changed.

## Inputs and action gate

- The structured `(Details I can give you: {...})` block is authoritative. Use its exact values when prose conflicts; never repair, substitute, or mix values.
- For modification, `old_check_in_date` and `old_check_out_date` identify the original booking; the other fields describe the requested new stay.
- Preserve placeholders and zeros. Ask about genuinely absent or unintelligible required values without acting.
- Before acting, re-read that action's entire constraint list; similar actions have different limits.
- After all checks pass, call the target exactly once with the details block's values. Validation helpers do not perform the action. A target returning `true` does not make an invalid action valid.

## Dates, rooms, and cost

- A stay covers `[check_in_date, check_out_date)`: checkout day is not a required night. One particular room of the requested type must list every required date. Never combine rooms, shorten stays, or substitute types.
- Ranges overlap only when each starts before the other's checkout; touching checkout/check-in dates do not overlap. For modification, exclude only the reservation identified by the old dates.
- Cost is nightly price times exact nights. For modification, required amount is **new room price × new nights − original room price × original nights**, not full new-stay cost. Obtain the original booking for its actual room type.
- “No earlier than N days after” means the **inclusive earliest calendar date is interaction date + N days**, not merely later than today. Also enforce the inclusive latest date. Examples: December 2 gives earliest December 9 for 7 days and December 12 for 10 days; December 1 gives earliest December 11 for 10 days.
- An old-check-in cutoff is `15:00 on old_check_in_date − N hours`; interaction time must be at or before it. Convert hours precisely: 48h=2 days, 96h=4 days, 192h=8 days. For example, old check-in December 10 with 192h gives cutoff December 2 at 15:00, so December 2 at 20:04 is too late.

## Modification: mandatory stop checklist

For `modify_reservation`, retrieve the original booking and availability, then check:

1. One room of the structured `room_type` covers every new night.
2. Structured `amount >= new cost − original cost`.
3. If an overlap rule is listed, retrieve all bookings and check every other booking for that guest. Finding only the original means no overlap.
4. Obtain interaction time and **separately calculate** the new-check-in earliest/latest dates and, when listed, the old-check-in cutoff. Do not act if either fails.
5. Apply the length/loyalty OR rule only if listed: either branch suffices; look up loyalty only if stay length fails, and only gold or platinum qualifies.

**Do not call `modify_reservation` when any check fails.** Recent failures all called it despite a failed date rule: available, affordable dates can still be too early. Gold/platinum loyalty does **not** waive availability, amount, overlap, windows, or cutoffs. A passed cutoff does not excuse a failed window, or vice versa.

## Booking

Before `book_room`, check full-stay availability, `amount >= total cost`, every listed overlap and date-window condition, and the stay-length/loyalty OR rule. Retrieve all bookings for overlap checks. Loyalty waives only the length branch.

## Room service

Join the room's check-in record through its booking ID to booking details and confirm the named guest. Validate order type, items, room ID, and payment method; compute the fee.

- Non-loyalty payment: require supplied `amount >= computed fee`.
- Loyalty points: retrieve current points and require `points >= 10 × computed fee`; dollars do not replace this check.
- When the order-count rule is listed, get interaction date and inspect the matching booking's `room_service` count for that guest, room, and date. Require count **< 3**. Decline 3 even if order details show fewer entries; missing count means zero.
- Only when listed, enforce inclusive 08:00–22:00 service hours. Using interaction date for the count does not create an hours rule.
- After validation, call `place_room_service_order`; otherwise no order exists.

## Other actions

- Cancellation: require the matching confirmed reservation and satisfy the listed old-check-in cutoff.
- Check-in: require matching confirmed reservation, accepted ID type, and age at least 18; when listed, require interaction time on/after 15:00 on the interaction date.
- Checkout: confirm the named guest through check-in/booking records; require returned key and, when listed, interaction time before 11:00.
- Room change: confirm checked-in guest; require `amount >= (new price − old price) × remaining nights`; validate reason and prior-change limit only when listed.
- Loyalty registration: verify the guest is not already enrolled.

Confirm success concisely, never after failure or without the target call.

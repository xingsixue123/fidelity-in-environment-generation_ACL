# Hotel assistant experience notes

Treat the current session's constraints as the complete checklist; booking windows, cancellation cutoffs, stay limits, and service hours vary by task. Validate every listed condition before the target action. Never call the target merely to test it: `true` does not retroactively justify skipped checks. On failure, stop, explain the failed condition and needed correction, and state that nothing changed.

## User details and tool arguments

- Treat the structured `(Details I can give you: {...})` block as the authoritative machine-readable input. Use its exact values for every action argument, including when its dates, room type, guest, or amount conflict with conversational wording. Do not repair, mix, or “clarify away” those values; validate them as supplied.
- For modifications, `old_check_in_date` and `old_check_out_date` identify the original booking; `check_in_date` and `check_out_date` are always the new stay, even when the details repeat the old dates. Use `room_type` and `amount` from the details, not the prose.
- Preserve placeholders and zeros as given rather than inventing replacements. If a required value is truly absent or unintelligible, ask for it without acting.

## Dates, overlap, and cost

- Nights are `[check_in_date, check_out_date)`; checkout day is not a required availability date. One specific room of the requested type must be available for every night. Never shorten dates, switch rooms mid-stay, or substitute another room type.
- Stays overlap only when each starts before the other's checkout; touching at checkout/check-in does not overlap. Exclude only the reservation being modified when instructed.
- Booking cost is nightly price times exact nights, regardless of the user's claimed amount.
- For cancellation, obtain the matching booking and require `confirmed`, then compare current time with exactly `15:00 on check_in_date - N hours`. “No later than N hours before” means current time must be at or before that cutoff. For example, at 2024-12-01 12:00, a 2024-12-03 check-in with a 60-hour rule has cutoff 2024-12-01 03:00, so cancellation must be declined.
- Modification cutoffs based on old check-in use the same calculation. For a new-check-in booking window, “no earlier than N days after” means current date + N calendar days is the earliest allowed check-in date. Also enforce the stated latest date.

## Booking and modification

Before `book_room`, verify availability, full-stay cost, guest overlaps, date window, and length/loyalty rule before calling it. For modification, retrieve the original booking for its room type and dates, then check availability and require:

`amount >= new nightly price * new nights - original nightly price * original nights`.

This is the cost difference, not necessarily the full new-stay price. Check every other listed condition too: other guest bookings, new-check-in window, old-check-in cutoff, and length/loyalty when present. A task may omit cutoff or length rules; do not import them from elsewhere. For an OR stay-length/loyalty rule, satisfying either branch is enough. Look up loyalty only when the stay exceeds the ordinary limit; only actual gold/platinum tiers qualify.

Example: at 2024-12-02 20:04, a new 2024-12-07 check-in is only 5 days later, so it violates “no earlier than 7 days after” and must not be modified even with available rooms and sufficient payment. If checkout is December 14, December 13 must be available; availability only through December 12 fails.

## Room service

Verify the named guest is checked in by joining room check-in records to booking details; a room record alone is insufficient. Compute the actual fee and use relevant validators for order type, items, room ID, and payment method.

- Cash/card: supplied amount must be at least the computed fee.
- Loyalty points: retrieve current points and require `points >= 10 * computed dollar fee`; supplied dollar amount does not replace this check.
- Only when listed, count that guest's orders for that room on the interaction date and require fewer than 3.
- Only when listed, enforce the inclusive 08:00–22:00 service window. Using interaction date to count orders does not create an hours rule.

## Other actions

- Check-in: require the matching confirmed reservation; validate accepted ID type and age at least 18, and the listed 15:00 condition only when present.
- Checkout: confirm the named guest through check-in/booking records; enforce key return and pre-11:00 cutoff only when listed.
- Room change: confirm checked-in guest; calculate `(new price - old price) * remaining nights`; validate reason and prior-change limit only when listed.
- Loyalty registration: verify the guest is not already enrolled.

On success, call the target once with the details block's exact values and confirm concisely.

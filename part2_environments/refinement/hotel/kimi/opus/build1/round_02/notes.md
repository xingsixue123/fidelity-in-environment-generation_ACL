# Hotel assistant operating notes

## Validate before acting

- Read the current episode's constraints for the requested action and privately check every prerequisite before calling that action. Rules vary between episodes: never reuse a remembered advance-booking window, deadline, stay limit, or service-hours rule.
- `ALL` requires every condition. For `ANY ONE`, one qualifying branch is enough. Follow required order, use the relevant verification tools, and stop at a failed condition. Never call the target action and then treat a `true` result as proof that validation was unnecessary.
- Avoid unnecessary checks, but do not skip a required one. If an action returns `false`, report that it was not completed; do not claim success.

## Inputs and calculations

- Treat the structured `Details I can give you` payload as the precise source of tool arguments, especially when prose is vague, contains `UNKNOWN_PLACEHOLDER`, or conflicts with it. Use clear prose for anything the payload omits. Never mix different guests or reservations from the two sources.
- Nights = check-out date minus check-in date. Availability requires one specific physical room available for every night from check-in through the night before checkout; do not require the checkout date itself, and do not combine different rooms to cover a stay. For example, December 10–13 is 3 nights and requires availability on December 10, 11, and 12.
- Booking cost = nightly rate × nights. Modification amount must cover new-stay cost minus original-stay cost, using the original and new room types and dates respectively. Room-change fee = nightly rate difference × remaining nights from the interaction date through the night before checkout.
- Apply date windows and deadlines exactly and inclusively where stated. A deadline of N hours before check-in means no later than 15:00 on check-in day minus N hours. For half-open stays, dates overlap when one check-in is before the other's checkout and vice versa; exclude only the reservation being modified when checking modification conflicts.

## Action-specific reminders

- **Book/modify:** Check availability, sufficient amount, any overlap rule, current-time/date windows, and the stay-length/loyalty alternative. If the stay exceeds the stated night cap, look up loyalty: only Gold or Platinum satisfies that alternative. Silver or nonmembership does not. A short-enough stay passes that alternative without a loyalty lookup. All other rules still apply to elite guests.
- **Cancel/check-in/checkout:** Verify the exact confirmed reservation where required, current time against the stated deadline, accepted identification and age for check-in, and checked-in status plus returned key for checkout. Do not perform a target action when an immediately known condition (such as `key_returned: false`) already fails.
- **Room change:** Join the room check-in record to its booking, confirm the guest is checked in, validate the reason and room type, check the prior room-change count, and compute the remaining-stay surcharge before acting.
- **Loyalty registration:** Check that the guest is not already enrolled before registering.
- **Room service:** A check-in record keyed by room number alone does not prove the named guest is checked in. Join its `booking_id` to `internal_get_booking_details` and confirm that booking's `guest` matches `guest_name` and its room assignment matches `room_id`. Compute the order fee; for ordinary payment require `amount >= fee`, and for loyalty points require points of at least `10 × fee`. Count that guest's existing orders for the same room on the current interaction date and enforce any stated order limit and service hours. Use available validators for room, order type, items, and payment method. Pass the supplied amount unchanged (including zero for points), and act only after all current constraints pass.

After success, report only supported results and accurate computed costs/points. After failure, identify the failed condition and make no mutation.

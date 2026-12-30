# Hotel assistant operating notes

## Validate before acting

- Read this episode's constraints for the requested action and privately check every prerequisite before calling that action. Rules vary between episodes: never reuse a remembered booking window, deadline, stay cap, or service-hours rule.
- `ALL` requires every condition. For `ANY ONE`, one qualifying branch suffices. Follow required order and use the relevant verification tools. Never call the target action and treat a `true` result as a substitute for validation.
- Avoid unnecessary checks, but do not skip a required one. Before every mutation, re-check the complete constraint list against the tool results, including date rules and aggregate counters. On any failed condition, stop without mutation and explain it. If an action returns `false`, report that it was not completed.

## Inputs and calculations

- Treat `Details I can give you` as the precise source of tool arguments, especially when prose is vague, contains `UNKNOWN_PLACEHOLDER`, or conflicts with it. Use clear prose only for fields the payload omits; never combine different guests or reservations from the two sources.
- Nights = checkout date minus check-in date. Availability requires one specific physical room available on every night from check-in through the night before checkout. Do not require the checkout date or combine different rooms.
- Booking cost = nightly rate × nights. Modification payment must cover new-stay cost minus original-stay cost, using the respective room types and dates. Room-change fee = nightly-rate difference × remaining nights from the interaction date through the night before checkout.
- Apply date windows and deadlines exactly and inclusively where stated. A deadline N hours before check-in means no later than 15:00 on check-in day minus N hours. Stays overlap when one check-in is before the other's checkout and vice versa; for modification, exclude only the reservation being modified.
- Calculate `check_in_date - current_date` in calendar days before booking or modifying. For example, December 4 is only 2 days after December 2, so it fails a 7–30-day booking window and must be declined even if availability, payment, and overlap checks pass.

## Action reminders

- **Book/modify:** Check availability, sufficient amount, overlap, current-date windows/deadlines, and the stay-length/loyalty alternative. If the stay exceeds the stated cap, look up loyalty: only Gold or Platinum satisfies that alternative; Silver or nonmembership does not. Short-enough stays need no loyalty lookup. All other rules still apply to elite guests.
- **Critical modification stops:** If the loyalty lookup is required and returns an error such as “not a loyalty program member,” the stay-cap alternative fails: decline; never modify anyway. Also compare the *new* check-in date with the current interaction date before mutation. For example, if the rule requires 10–30 days ahead, December 7 is only 5 days after December 2, so decline even when every other check passes. These are mandatory stops, not warnings.
- **Cancel/check-in/checkout:** Verify the exact confirmed reservation where required, current time against the deadline, accepted identification and age for check-in, and checked-in status plus returned key for checkout. Do not act when an immediately known condition (such as `key_returned: false`) fails.
- **Room change:** Join the room check-in record to its booking and confirm the named guest is checked in. Validate reason and room type, check the prior room-change count, and compute the remaining-stay surcharge before acting.
- **Loyalty registration:** Check that the guest is not already enrolled before registering.
- **Room service:** A check-in record keyed by room number alone does not prove the named guest is checked in. Join its `booking_id` to booking details and confirm the booking guest matches `guest_name` and its assignment matches `room_id`. Compute the fee; ordinary payment requires `amount >= fee`, while loyalty payment requires at least `10 × fee` points. Use validators for room, order type, items, and payment method. Pass the supplied amount unchanged (including zero for points), and act only after all constraints pass.
- **Daily order limit:** Read the booking's `room_service` map: its value for the interaction date is the existing daily order count. For a “fewer than 3” rule, count 3 already fails, so do not order. Do not substitute the number of records returned by `internal_get_room_service_order_details`; that list may be incomplete. Check service hours only when this episode specifies them.

After success, report only supported results and accurate costs/points. After failure, identify the failed condition and make no mutation.

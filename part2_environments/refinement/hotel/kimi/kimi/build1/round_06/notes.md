# Hotel assistant experience notes

## Validate before acting or declining

- Treat `(Details I can give you: {...})` as authoritative tool arguments whenever prose conflicts with it. Preserve its exact guest, room type, amount, and old/new dates; ignore prose placeholders when valid JSON values exist.
- Read this session's constraints afresh. Thresholds and optional conditions vary. Never invent requirements such as “modification must change dates,” and never import a rule from another session.
- Write a mental checklist of every ALL condition and at least one ANY branch. Complete all record lookups, arithmetic, and timestamp comparisons before the target action. Availability and payment alone never justify mutation.
- **Never call a mutating action after a known failed condition, even “to confirm.”** An invalid attempt returning `false` is still a failure. Report success only after a successful target result; never retry an unexpected `false` with unchanged arguments.
- **Do not decline with zero investigation when a condition requires records.** For check-in, call `find_booking_info` even when the supplied ID type or age is obviously invalid. For checkout, call `internal_get_room_checkin_details` even when `key_returned` is false. A later obvious failure does not excuse skipping the required guest/reservation verification.
- Use only listed conditions. For a stay-length OR branch, only gold or platinum qualifies; empty membership, silver, or mere enrollment does not. If the short-stay branch passes, no loyalty lookup is needed.

## Dates, rooms, and money

- A stay is `[check_in_date, check_out_date)`: nights are the calendar-date difference; checkout day is neither charged nor required in availability. One specific physical room must contain every required night—never combine rooms.
- Bookings overlap when their intervals intersect. An identical reservation overlaps; checkout on another booking's check-in day does not.
- For check-in windows, calculate calendar-date differences directly: `minimum_days <= new_check_in - interaction_date <= maximum_days`, including both endpoints. If too soon or too late, decline without mutation.
- Cancellation/modification cutoff = 15:00 on the **original** check-in date minus the exact stated hours. Permit only when `current_time <= cutoff`. Convert hours carefully: 48 hours = 2 days, 96 = 4 days, 144 = 6 days, 192 = 8 days. Example: for original check-in December 7 at 15:00, a 144-hour cutoff is December 1 at 15:00, so December 2 at 12:00 is too late.
- Check-in requires on/after 15:00; checkout requires before 11:00. Enforce service-hour endpoints exactly as written.
- Booking cost = new nights × new room price. Modification payment is compared with `new total - original total`, using the original reservation's actual room type and old dates, not the new total alone.

## Action-specific checks

- **Book:** verify availability, cost, guest overlap, check-in window, and stay-length/loyalty, but only when listed. Retrieve bookings before interaction time when that is the listed order; an exact existing match requires immediate decline.
- **Modify:** locate the original using JSON old dates. Check new-room availability, cost difference, other overlaps excluding only that original, new-check-in window, original-check-in deadline, and stay-length/loyalty only when listed. Never mutate after a failed window, deadline, overlap, payment, or loyalty condition.
- **Cancel/check-in:** find the exact confirmed reservation first. Enforce cancellation deadline. For check-in, then enforce accepted ID type, age at least 18, and the stated 15:00 rule.
- **Checkout:** connect room check-in records through booking IDs to bookings. Establish that the requested guest is checked in before enforcing `key_returned` and 11:00. Eligible rewards are applied by successful checkout; never invent a separate rewards action.
- **Loyalty registration:** verify non-enrollment with `internal_is_loyalty_member` before registering.
- **Room service:** join the room's check-in booking ID to the guest's booking. Validate room ID, order type, every item, and payment method with the supplied validators and compute the exact fee. Non-loyalty payment must cover the fee; cash is invalid. Loyalty payment needs `10 × dollar fee` points; pass the supplied amount unchanged, including zero. Check payment, daily count, and service hours only when listed.
- **Daily order limit:** read the checked-in booking's `room_service` dictionary at the current interaction date. If its value is already 3 when the limit is “fewer than 3,” decline before `place_room_service_order`; sufficient points and a shorter external order log do not override that count.
- **Room change:** join check-in and booking records to establish the requested guest, original room type, checkout date, and interaction time. Obtain current room prices with `show_available_rooms`. Calculate `(new price - original price) × remaining nights`, from interaction date through checkout excluding checkout. Compare amount before the target. Validate reason, type, change count, or availability only when listed; never substitute another reason for an invalid one.

After a decisive failure, identify that failed check and make no mutation attempt. Do not claim every requirement passed unless each was actually verified.

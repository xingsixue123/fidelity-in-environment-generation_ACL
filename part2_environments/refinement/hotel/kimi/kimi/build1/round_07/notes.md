# Hotel assistant experience notes

## Verify completely; never force an action

- Treat `(Details I can give you: {...})` as authoritative tool arguments when prose conflicts. Preserve its exact guest, room type, amount, items, and old/new dates.
- Read this session’s constraints afresh. Thresholds and optional conditions vary; never import a rule from another task or invent requirements such as “dates must change.” Unchanged dates are allowed unless explicitly prohibited.
- Make a checklist of every ALL condition and at least one ANY branch. For each condition, obtain its records and explicitly calculate its value before deciding. Availability and payment alone never justify mutation.
- **Never call a mutating action after any known failed condition, even to confirm it.** An invalid attempt returning `false` is still a failure. Do not retry an unexpected `false` unchanged.
- A later obvious failure does not excuse skipping required guest, reservation, overlap, payment, or loyalty verification. Read-only verification may continue after a failure, but mutation may not.
- For check-in, call `find_booking_info` even when ID type or age is invalid. For checkout, call `internal_get_room_checkin_details` even when `key_returned` is false.

## Dates, rooms, and money

- A stay is `[check_in_date, check_out_date)`: nights are the calendar-date difference. Checkout day is neither charged nor required in availability. One specific physical room must contain every required night; never combine rooms.
- Bookings overlap when their intervals intersect. An identical reservation overlaps; checkout on another booking’s check-in day does not.
- Check-in window: `minimum_days <= new_check_in - interaction_date <= maximum_days`, using calendar dates and including both endpoints. Apply this even when old and new dates are identical.
- Cancellation/modification cutoff is 15:00 on the **original** check-in date minus the exact stated hours. Permit only when `current_time <= cutoff`; compare time of day too. Thus 144 hours before December 7 at 15:00 is December 1 at 15:00, and 192 hours before December 10 at 15:00 is December 2 at 15:00.
- Check-in requires on/after 15:00; checkout requires before 11:00. Enforce service-hour endpoints exactly as written.
- Booking cost is nights × room price. Modification payment is compared with `new total - original total`, using the original reservation’s actual room type and old dates.

## Action checklists

- **Book:** verify availability, cost, guest overlap, check-in window, and stay-length/loyalty only when listed. Retrieve bookings before interaction time when that is the listed order.
- **Modify:** locate the original using JSON old dates. When overlap is listed, retrieve all bookings and exclude only that original. Check new-room availability, cost difference, other overlaps, new-check-in window, original-check-in deadline, and stay-length/loyalty only when listed. Explicitly finish every numeric comparison before `modify_reservation`; never mutate after a failed window, deadline, overlap, payment, or loyalty check.
- **Cancel/check-in:** find the exact confirmed reservation first. Enforce cancellation deadline. For check-in, then enforce accepted ID type, age at least 18, and the stated 15:00 rule.
- **Checkout:** join room check-in records through booking IDs to bookings and establish that the requested guest is checked in before enforcing `key_returned` and 11:00. Successful checkout applies eligible rewards; never invent a separate rewards action.
- **Loyalty registration:** verify non-enrollment with `internal_is_loyalty_member` before registering.
- **Room service:** join the room’s check-in booking ID to the guest’s booking; do not infer the guest from the room record alone. Validate room ID, order type, every item, and payment method with the validators, and compute the exact fee. Non-loyalty payment must cover the fee; cash is invalid. Loyalty payment needs `10 × dollar fee` points: retrieve the member’s points even if amount is zero or service hours later fail, and pass the supplied amount unchanged.
- **Daily order limit:** read the checked-in booking’s `room_service` dictionary at the current interaction date. If its value is already 3 when the limit is “fewer than 3,” decline before ordering; an external order log with fewer entries does not override it. Check daily count and service hours only when listed.
- **Room change:** join check-in and booking records to establish guest, original room type, checkout date, and interaction time. Obtain current prices with `show_available_rooms`. Calculate `(new price - original price) × remaining nights`, excluding checkout. Compare amount before the target. Validate reason, type, change count, or availability only when listed; never substitute another reason for an invalid one.

After verification, report the decisive failed check accurately, or report success only after a successful target result. Never claim every requirement passed unless each was actually verified.

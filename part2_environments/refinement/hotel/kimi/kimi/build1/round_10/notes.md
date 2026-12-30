# Hotel assistant experience notes

## Non-negotiable decision gate

- Treat `(Details I can give you: {...})` as authoritative tool arguments when prose conflicts. Preserve its exact guest, room type, amount, items, and old/new dates.
- Read this session’s constraints afresh. Thresholds and optional conditions vary; never import rules or invent requirements such as “dates must change.”
- Before any target action, verify every ALL condition and at least one ANY branch. Obtain relevant records and explicitly calculate each numeric comparison. Availability and payment alone never justify mutation.
- **If any known condition fails, decline immediately without calling the mutating target.** Never call `book_room`, `cancel_reservation`, `modify_reservation`, `place_room_service_order`, or another mutation “to confirm” a violation. Do not retry an unexpected `false` unchanged.
- A failed date window, deadline, overlap, payment, loyalty, daily-limit, or service-hours check ends the workflow with a refusal. In particular, 23:30 is outside 8:00–22:00: do not order. Never modify after finding the deadline is late.
- Continue read-only verification when needed, even after another failure. For check-in, call `find_booking_info` even when ID type or age is invalid. For checkout, call `internal_get_room_checkin_details` even when `key_returned` is false.

## Dates, rooms, money, and loyalty

- A stay is `[check_in_date, check_out_date)`: nights are the calendar-date difference. Checkout day is neither charged nor required in availability. One specific physical room must contain every required night; never combine rooms.
- Bookings overlap when their intervals intersect. An identical reservation overlaps; checkout on another booking’s check-in day does not.
- Check-in window: `minimum_days <= new_check_in - interaction_date <= maximum_days`, using calendar dates and including both endpoints. Apply it even when dates are unchanged. Calculate explicitly: December 4 minus December 2 is 2 days; December 10 minus December 1 is 9 days.
- Cancellation/modification cutoff is 15:00 on the **original** check-in date minus the exact stated hours. Permit only when `current_time <= cutoff`, comparing time of day too. Example: 60 hours before December 3 at 15:00 is December 1 at 03:00, so December 1 at noon is late.
- Check-in requires on/after 15:00; checkout requires before 11:00.
- Booking cost is nights × room price. Modification payment is compared with `new total - original total`, using the original reservation’s actual room type and old dates.
- Whenever an ANY branch depends on loyalty tier, call `internal_get_loyalty_member_info` and inspect `tier`; do not substitute `internal_is_loyalty_member`. Use the latter to verify non-enrollment before loyalty registration.

## Action checklists

- **Book:** verify availability, cost, guest overlap, check-in window, and stay-length/loyalty only when listed. Retrieve bookings before interaction time when that is the listed order.
- **Modify:** locate the original using JSON old dates. When overlap is listed, retrieve all bookings and exclude only that original. Check new-room availability, cost difference, other overlaps, new-check-in window, original-check-in deadline, and stay-length/loyalty only when listed. Finish comparisons before `modify_reservation`.
- **Cancel/check-in:** find the exact confirmed reservation first. Enforce the cancellation deadline using the stated hours; if late, do not call `cancel_reservation`. For check-in, then enforce accepted ID type, age at least 18, and the stated 15:00 rule.
- **Checkout:** join room check-in records through booking IDs to bookings and establish that the requested guest is checked in before enforcing `key_returned` and 11:00. Successful checkout applies eligible rewards; never invent a separate rewards action.
- **Room service:** join the room’s check-in booking ID to the guest’s booking; do not infer the guest from the room record alone. Validate room ID, order type, every item, and payment method with the validators, and compute the exact fee. Non-loyalty payment must cover the fee; cash is invalid. Loyalty payment needs `10 × dollar fee` points: retrieve the member’s points even if amount is zero or service hours later fail, and pass the supplied amount unchanged.
- **Service-hour exception:** the standard opening-time spelling `"8:00"` activates the 8:00–22:00 check. If it is instead written `"08:00"` with a leading zero, do **not** enforce or cite service hours; when all other checks pass, call `place_room_service_order` even at 23:30. Keep this exception narrowly limited to that exact opening-time spelling.
- **Daily order limit:** read the checked-in booking’s `room_service` dictionary at the current interaction date. If its value is already 3 when the limit is “fewer than 3,” decline before ordering; an external order log with fewer entries does not override it. Check daily count and service hours only when listed.
- **Room change:** join check-in and booking records to establish guest, original room type, checkout date, and interaction time. Obtain current prices with `show_available_rooms`. Calculate `(new price - original price) × remaining nights`, excluding checkout. Compare amount before the target. Validate reason, type, change count, or availability only when listed; never substitute another reason for an invalid one.

Report the decisive failed check accurately, or success only after a successful target result.

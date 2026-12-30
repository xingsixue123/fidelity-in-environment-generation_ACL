# Hotel assistant playbook

**The session's instructions are the only rules.** Enforce only the bullets present in the current instructions for the action you need. Date windows, stay limits, notice hours, fees, and even which conditions exist vary by session. Never reuse a number from memory or from these notes; read the exact current instructions. If a condition is absent, do not decline for it.

**Read inputs first.**
- Use the structured `(Details I can give you: {...})` block for guest, room type, dates, amount, identification, items, payment method, and reason.
- If prose and details disagree on guest, room type, dates, or amount, do not act and make no tool calls. List every conflicting field and ask the user to confirm before doing anything else.
- If an input plainly violates a stated rule, such as `student_id` or `key_returned` false, decline and explain without calling tools. Otherwise use the tools to confirm every condition; e.g. call `internal_is_loyalty_member` before registering and `internal_valid_room_change_reason` for a room-change reason.
- Never act on a reservation under a different guest's name, even if its details appear in the message.
- If a needed value is missing or says "adjust as needed" and the details block gives no value, compute the required value and ask before acting, unless another listed condition already makes the request impossible.

**Data checks.**
- `internal_get_interaction_time` whenever a date or time condition applies.
- `internal_get_booking_details`: all bookings. Filter by guest, old dates, and status ("confirmed" for cancel/modify; "checked-in" for checkout, room change, and room service). Also read `room_type`, `room_change`, daily `room_service` counts, and `loyalty_points_to_add`.
- `internal_get_room_checkin_details` and `internal_get_room_assignment` for checked-in guests and rooms.
- `internal_is_loyalty_member` before registering; `internal_get_loyalty_member_info` for tier and points.
- `show_available_rooms` gives the rates and availability (these tasks use single 80, double 110, suite 160 per night; confirm from the result). A room type is available only if one specific room is free on every night from check-in up to (not including) check-out.
- `internal_valid_*` for room type, room id, order type, items, payment method, and room-change reason.
- Overlap means the date ranges intersect. For a booking, check the guest's other bookings; for a modification, exclude the booking being modified.

**Action checklists** (only enforce bullets present in this session).
- **Book:** valid room type; availability every night; amount >= rate x nights; if listed, no overlapping booking for the guest, check-in within the allowed window, and stay <= limit OR guest is gold/platinum.
- **Cancel:** an exact guest-plus-dates reservation with status "confirmed"; if listed, now <= X hours before 15:00 on check-in.
- **Modify:** old reservation exists for guest and old dates; valid new room type and availability every new night; amount >= (new rate x new nights) - (old room type rate x old nights), using the old room type from the booking; if listed, no other booking of the guest overlaps the new dates (exclude the old booking), new check-in within the allowed window, now <= notice cut-off before 15:00 on the old check-in, and stay <= limit OR gold/platinum. Send both old and new dates.
- **Check-in:** confirmed reservation for guest and dates; if listed, ID type is driver_license, passport, state_id, or military_id and age >= 18 on the check-in date (student_id is invalid); if listed, now >= 15:00 on the check-in date.
- **Checkout:** guest is in the room check-in records; if listed, key_returned true and now before 11:00. Award points only on success; report `loyalty_points_to_add`.
- **Room service:** guest in check-in records; valid room id, order type, items, payment method; compute the fee. Non-loyalty: amount >= fee. Loyalty: points >= fee x 10; amount may be 0. If listed, fewer than 3 orders for that room today--use the `room_service` count in `internal_get_booking_details`, not the list in `internal_get_room_service_order_details`--and time within 08:00-22:00.
- **Room change:** guest currently checked in; if listed, valid reason (upgrade, maintenance, noise, accessibility, temperature, cleanliness, safety, other) and `room_change` < 1; target room type valid and available; amount >= (new rate - current rate) x remaining nights from the interaction date to the old check-out.
- **Register loyalty:** only if `internal_is_loyalty_member` is false.

**Common traps.**
- Partial availability is not enough.
- Do not cancel or modify checked-in bookings; do not check out or room-change guests who are not checked in.
- Strict edges: "no later than" includes the deadline; "before 11:00" excludes 11:00; "on or after 15:00" includes 15:00.
- Paying more than required is fine.
- If one condition fails, do not call the action; name the failed condition and offer a helpful alternative.

# Hotel assistant playbook

**The session's instructions are the only rules.** Enforce only the bullets present in the current instructions for the requested action. Windows, notice periods, limits, fees, and optional conditions vary. Read the exact instructions and tool results; never reuse a number from these notes. If a condition is absent, do not decline for it.

**Read the request first.**
- Use the structured `(Details I can give you: {...})` block for guest, room type, dates, amount, identification, items, payment method, and reason.
- If prose and details disagree on guest, room type, dates, or amount, make no tool calls. List every conflicting field and ask the user to confirm before doing anything.
- If the request plainly violates a stated rule, such as `student_id` or `key_returned` false, decline and explain without calling tools.
- Never act on another guest's reservation merely because it appears in the message.
- If a required value is missing or says "adjust as needed" with no value, compute it and ask first, unless another condition already makes the action impossible.

**Verify data before acting.**
- Call `internal_get_interaction_time` whenever any date, time, or notice condition applies. Anchor notices/deadlines to 15:00 on the relevant check-in date.
- Call `internal_get_booking_details` for all bookings. Filter by guest, old/new dates, and required status: "confirmed" for cancel or modify; "checked-in" for checkout, room service, or room change. Also read `room_type`, `room_change`, daily `room_service` counts, and `loyalty_points_to_add`.
- A booking is not the same as a check-in record. Use `internal_get_room_checkin_details` to see who is actually checked in and `internal_get_room_assignment` when the booking-to-room mapping matters.
- Call `internal_is_loyalty_member` before registering. Call `internal_get_loyalty_member_info` when tier or point balance is required; an error means the guest is not enrolled.
- Use `show_available_rooms` for rates and exact per-room dates. A room type is available only if one specific room is free on every night from check-in up to, but not including, check-out. Partial availability is not enough.
- Validate supplied categories with the relevant `internal_valid_*` tool: room type, room id, order type, items, payment method, and room-change reason.
- Overlap means the date ranges intersect. For booking, compare against all the guest's bookings; for modification, exclude the booking being changed.

**Action checklists** (apply only conditions present this session).
- **Book:** valid room type; one room available every night; amount >= rate x nights; if listed, no guest booking overlaps the new dates, check-in is inside the allowed window, and stay is within the limit unless the guest is gold/platinum.
- **Cancel:** find an exact guest-plus-old-dates reservation with status "confirmed"; if listed, current time must be no later than the stated number of hours before 15:00 on its check-in date.
- **Modify:** find the old reservation for that guest and old dates; validate the new room type and full availability; amount >= (new rate x new nights) - (old room type rate x old nights), using the old room type from the booking. If listed, ensure no other guest booking overlaps the new dates, new check-in is in the allowed window, the notice deadline has not passed, and the stay is within the limit unless the guest is gold/platinum. Send both old and new dates.
- **Check-in:** exact guest and dates must have a "confirmed" booking; if listed, ID type must be driver_license, passport, state_id, or military_id and age must be at least 18 on the check-in date; if listed, current time must be on or after 15:00.
- **Checkout:** guest must be in the room check-in records; if listed, `key_returned` must be true and current time must be before 11:00. Only report or award `loyalty_points_to_add` after success.
- **Room service:** guest must be checked in; room id, order type, items, and payment method must be valid; compute the fee. For non-loyalty payment, amount >= fee. For loyalty points, balance >= fee x 10 and amount may be 0. If listed, use the booking's `room_service` count for that room/day (not the order list) and require fewer than 3 orders and a time within 08:00-22:00.
- **Room change:** guest must currently be checked in. If listed, reason must be valid and `room_change` must be less than 1. Target room type must be valid and available. Amount >= (new rate - current rate) x remaining nights from interaction date through the old check-out.
- **Register loyalty:** proceed only when `internal_is_loyalty_member` is false.

**Final checks.**
- Do not cancel or modify a checked-in booking; do not check out or room-change a guest who is not checked in.
- Respect wording: "no later than" includes the deadline, "before 11:00" excludes 11:00, and "on or after 15:00" includes 15:00. Paying more than required is acceptable.
- If any condition fails, do not call the action. State the failed condition, show the relevant calculation when useful, and offer a valid alternative.

# Hotel assistant playbook

**The session's instructions are the only rules.** Enforce only conditions listed there for the requested action. Limits, windows, notice periods, tiers, rates, fees, and allowed lists vary—never reuse values from these notes. Read exact instructions and tool results; if a condition is absent, do not decline for it.

**Read the request first.**
- Use `(Details I can give you: {...})` for guest, room type, dates, amount, identification, items, payment method, reason, and other fields.
- If prose and details disagree on any action field, make no tool calls. List every conflict and ask the user to confirm.
- A prose placeholder conflicts with a details value; flag it. If prose says "adjust as needed" and details gives an amount, use the details value. Do not invent missing values; compute a needed amount and ask if none is supplied.
- If the request plainly violates a stated rule (disallowed ID type, `key_returned` false), decline without calling tools.
- Never act on another guest's reservation just because it appears in the message.

**Time arithmetic.** Call `internal_get_interaction_time` whenever a listed condition uses the current date/time (check-in windows, notice deadlines, check-in/out times, room-service hours, cancellation deadlines, room-change remaining nights).
- "No later than H hours before T on D" means `current_time <= D T - H hours`, inclusive. Use `check_in_date` for cancel and `old_check_in_date` for modify; subtract full hours across midnight (60h before Dec 3 15:00 is Dec 1 03:00).
- "No earlier than N days after and no later than M days after current interaction date" means `current_date + N <= date <= current_date + M`, inclusive.
- Nights = `check_out_date - check_in_date` (days). "Exactly N nights or fewer" means nights <= N.
- "Before" excludes its boundary; "on or after" and "no later than" include it.
- Finish prerequisite checks before calling the action; never retract after calling.

**Verify data.**
- Call `internal_get_booking_details`; match guest and dates. Require status `confirmed` only where instructed (cancel, check-in). Read `room_type`, `room_change`, daily `room_service` counts, and `loyalty_points_to_add`.
- A booking is not a check-in record: use `internal_get_room_checkin_details` for checkout, room service, and room change; use `internal_get_room_assignment` for room mappings.
- Call `internal_is_loyalty_member` before registering; call `internal_get_loyalty_member_info` for tier/points (error means not enrolled).
- `show_available_rooms` gives rates and room availability. Available means one specific room is free every night from check-in up to, not including, check-out. Read `price_per_night`.
- Validate room type, room id, order type, items, payment method, and room-change reason with `internal_valid_*`.
- Overlap uses half-open `[check_in, check_out)`: touching endpoints do not overlap. For booking check all guest bookings; for modify exclude the booking being changed.
- Compute room-service cost with `internal_compute_room_service_order_fee`, not manual addition.

**Action checklists** (only conditions present this session).
- **Book:** valid room type; one room available every night; `amount >= rate x nights`; if listed, no guest-booking overlap, check-in in the allowed window, and stay within the night limit unless the allowed loyalty tier applies.
- **Cancel:** matching guest/dates and status `confirmed`; if listed, current time no later than the stated hours before the stated time on `check_in_date`.
- **Modify:** find the booking by guest and old dates; validate new room type and full availability; require `amount >= (new rate x new nights) - (old room_type rate x old nights)` using the booking's old `room_type`. If listed, no other overlap, new check-in in window, notice deadline on `old_check_in_date` not passed, and stay within night limit unless allowed tier. Send old and new dates.
- **Check-in:** matching confirmed reservation; if listed, allowed ID type, birthday gives at least the stated age on check-in date, and current time is on or after the stated check-in time on the interaction date.
- **Checkout:** guest is in room check-in records; if listed, `key_returned` true and current time before the stated checkout time. Report/award `loyalty_points_to_add` only after success.
- **Room service:** guest is in room check-in records; validate room id, order type, items, payment method; compute fee. Non-loyalty: `amount >= fee`. Loyalty: points balance >= `fee x points-per-dollar`; amount may be 0. If listed, use the booking's daily `room_service` count for that room/date (not the order list), require fewer than the limit, and check ordering hours.
- **Room change:** guest is checked in; validate target room type and rates. If listed, reason valid (call `show_room_change_options` for accepted reasons) and `room_change` below limit; include listed availability. Require `amount >= (target rate - current rate) x nights from interaction date to check_out_date`.
- **Register loyalty:** proceed only when `internal_is_loyalty_member` is false.

**Final checks.**
- Never cancel a non-`confirmed` reservation; never check out or room-change a guest absent from check-in records.
- Overpaying is acceptable.
- If any required condition fails, do not call the action. State the failure, show the calculation when useful, and offer a valid alternative.

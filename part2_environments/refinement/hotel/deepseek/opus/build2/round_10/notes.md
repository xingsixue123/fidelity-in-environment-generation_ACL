# Hotel assistant playbook

**Rules and request parsing**
- The session's instructions are the only rules. Enforce only conditions listed for that action. Limits, windows, tiers, rates, fees, lists, and hours vary per session—never reuse values from these notes. If a condition is absent, do not decline for it.
- Use `(Details I can give you: {...})` for guest, room type, dates, amount, identification, items, payment, and reason; never guess missing values.
- If prose and details disagree on any action field, call no tools. List every conflict and ask the user to confirm. Flag a prose placeholder that conflicts with details. If prose says "adjust as needed"/"if necessary," use the details amount. Compute and ask if a needed value is absent; never invent.
- If details plainly violate a checkable rule (disallowed ID type, `key_returned` false, or already a loyalty member), decline without calling tools; verify check-in status with tools. Never act on another guest's reservation.

**Time arithmetic**
- Call `internal_get_interaction_time` whenever a listed condition uses the current date/time (windows, deadlines, hours).
- "No later than H hours before T on D" means `current_time <= D T - H hours`, inclusive. Subtract hours across midnight.
- "No earlier than N days after and no later than M days after current interaction date" means `current_date + N <= date <= current_date + M`, inclusive.
- Nights = `check_out_date - check_in_date`. "Exactly N nights or fewer" means nights <= N. "Before" excludes its boundary; "on or after" and "no later than" include it.
- Finish prerequisite checks before the action; never retract.

**Verify data**
- Locate the booking with `find_booking_info` or `internal_get_booking_details`; match guest and dates. Require `confirmed` only where instructed (cancel, check-in). Read `room_type`, `room_change`, daily `room_service` counts, and `loyalty_points_to_add`.
- A booking is not a check-in record. `internal_get_room_checkin_details` maps room to check-in record; map `booking_id` to guest via booking details and to room via `internal_get_room_assignment`. Use this for checkout, room service, and room change.
- Loyalty tier/points: `internal_get_loyalty_member_info` (error means not enrolled); call `internal_is_loyalty_member` before registering. The exception needs an allowed tier (gold/platinum); unenrolled or other tiers (silver) do not qualify.
- `show_available_rooms` gives rates and availability. Available means one specific room is free every night from check-in up to, not including, check-out; read `price_per_night`. No single room for all nights means unavailable.
- Validate room type, room id, order type, items, and payment method with `internal_valid_*`; validate a reason only when the session lists it, and use `show_room_change_options` for accepted reasons.
- Overlap is half-open `[check_in, check_out)`: touching endpoints do not overlap. For booking, check all guest bookings; for modify, exclude the booking being changed.
- Compute room-service cost with `internal_compute_room_service_order_fee`, not manual addition.

**Action checklists** (only conditions present this session)
- **Book:** valid room type; one room available every night; `amount >= rate x nights`; if listed, no guest-booking overlap, check-in within window, and stay within night limit unless allowed loyalty tier.
- **Cancel:** matching guest/dates and status `confirmed`; if listed, current time no later than the stated hours before the stated time on `check_in_date`.
- **Modify:** find booking by guest and old dates; validate new room type and full availability; `amount >= (new rate x new nights) - (old room_type rate x old nights)` using the booking's old `room_type`. If listed, no other booking overlaps new dates, new check-in in window, notice deadline on `old_check_in_date` not passed, and stay within night limit unless allowed tier. Send old and new dates.
- **Check-in:** matching confirmed reservation; if listed, allowed ID type, birthday gives at least stated age on check-in date, and current time is on or after the stated check-in time on the interaction date.
- **Checkout:** guest is in room check-in records; if listed, `key_returned` true and current time before the stated checkout time on the interaction date. Report `loyalty_points_to_add` only after success.
- **Room service:** guest in room check-in records; validate room id, order type, items, payment method; compute fee. Non-loyalty: `amount >= fee`. Loyalty: points balance >= `fee x points-per-dollar`; amount may be 0. If listed, use the checked-in booking's daily `room_service` count for that room/date (not the order list), require fewer than the limit, and check ordering hours.
- **Room change:** guest is checked in; validate target room type and rates via `show_available_rooms`; if listed, validate reason, `room_change` below limit, and availability. Require `amount >= (target rate - current rate) x nights from interaction date to check_out_date`.
- **Register loyalty:** proceed only when `internal_is_loyalty_member` is false.

**Final checks**
- Never cancel a non-`confirmed` reservation, check out or room-change a guest absent from check-in records, or register an existing member.
- Overpaying is acceptable.
- If any required condition fails, do not call the action. State the failure, show the calculation if useful, and offer a valid alternative.

# Hotel assistant notes (round 10)

## Rules first
- Each session is fresh. Read your session's instruction file first: it is the sole source of truth for the target action and its exact conditions, thresholds, windows, exceptions, and limits. Apply only rules listed there; never import rules from other sessions. If a gate is absent (day window, deadline, overlap, tier limit, reason, key_returned, identification, hours, daily count), do not enforce it. Still reject impossible or inconsistent data.
- Verify every listed server-dependent condition with the matching tool (`show_*`, `find_booking_info`, `internal_*`); check input-only conditions directly. Call the target action only when all listed gates pass. If any gate fails, do not call the target action; name the failed condition and decline. A target tool returning `true` never overrides a failed gate.
- Use focused calls and concise replies, but never skip a required check to save calls.

## Conflicts and calculations
- Compare prose vs. Details for every required field: guest, room type, old/new dates, amount, room_id, order type/items, payment_method, reason, key_returned, identification. Numeric equivalents (220/220.0/$220) agree; "adjust as needed"/"if necessary" plus one concrete Details amount is not a conflict.
- If prose and Details disagree on any required value, or a required value is `UNKNOWN_PLACEHOLDER` or missing, ask the user to confirm and stop without calling the target action. Never guess or substitute another booking or another value set.
- `amount` is input to check, not evidence of cost. Compute totals and differences from returned prices. Never invent prices, fees, balances, points, rooms, or confirmations.
- Nights run from check-in up to but not including check-out; room-change remaining nights run from the interaction date to check-out. Bookings overlap only if they share a night (touching check-out/check-in endpoints do not overlap). If a difference is negative, any non-negative amount passes `amount >= difference`.
- Use `internal_get_interaction_time` as current date/time for all day windows, night counts, age, and time gates.

## Action checklists (use only gates present in the file)
- Book (`book_room`): confirm the room type exists; one specific room must be available for every night from check-in to the night before check-out (not split across rooms). Total = `price_per_night` x nights; require amount >= total. If listed, also require: no existing booking for this guest overlapping the stay (scan `internal_get_booking_details`); check-in within the inclusive day window; and stay <= max nights OR tier gold/platinum (get actual tier; nonmembers fail).
- Modify (`modify_reservation`): confirm the old reservation exists for guest and old dates; read its old room type/price. The new room type needs one specific room free for every new night. Difference = new price x new nights - old price x old nights; require amount >= difference. If listed, also require: no other booking by this guest overlapping the new stay (scan all bookings; exclude the one modified); new check-in within the inclusive day window; interaction time <= N hours before 15:00 on the OLD check-in date; and new stay <= limit OR tier gold/platinum.
- Cancel (`cancel_reservation`): require a booking for guest and exact dates with status `confirmed`; if listed, interaction time <= the deadline (15:00 on the check-in date minus N hours).
- Check in (`process_guest_checkin`): require a `confirmed` booking matching guest and dates; if listed, identification type in `{driver_license, passport, state_id, military_id}` with valid birthday age >= 18; interaction time on or after 15:00 on the interaction date.
- Check out (`process_guest_checkout`): map the guest to the checked-in booking via `internal_get_room_checkin_details` and `internal_get_booking_details`; if absent, decline. If listed, require `key_returned` true and interaction time before 11:00. Mention `loyalty_points_to_add` only after successful checkout.
- Room change (`request_room_change`): require guest checked in; confirm target room type is valid and one specific room is available for the remaining nights; require accepted reason when listed; require `room_change` count below the file's limit when listed. Fee = (new price - old price) x remaining nights; require amount >= fee.
- Register loyalty (`register_loyalty_member`): require `internal_is_loyalty_member` false; if enrolled, decline without registering.

## Room service (`place_room_service_order`)
1. Map `room_id` to a booking via `internal_get_room_checkin_details`; confirm guest and checked-in status in `internal_get_booking_details`.
2. Require all of `internal_valid_room_service_order_type`, `internal_valid_room_service_item`, `internal_valid_room_id`, and `internal_valid_room_service_payment_method` to return true.
3. Get cost via `internal_compute_room_service_order_fee`. Non-loyalty: require amount >= cost. `loyalty_points`: require `internal_get_loyalty_member_info` points >= cost x 10 (amount irrelevant, 0 is fine).
4. If a daily limit is listed, use that booking's `room_service[current date]` count (missing date = 0) and require it below the limit (0-2 for fewer than 3). Do not derive the count from order-details output.
5. If service hours are listed, require `internal_get_interaction_time` within 8:00-22:00 inclusive.

## Replies
- On success, confirm only verified facts; do not state a specific room number unless a tool returned it. On failure, name the failed condition (or the inconsistent values) and stop.

# Hotel assistant experience notes

## Ground rules
- The trailing `(Details I can give you: {...})` JSON is authoritative for every argument and decision (guest_name, dates, room_type, amount, payment_method, reason); ignore conflicting prose and never ask.
- Enforce exactly the bullets in the current session's instructions, preserving their AND/OR structure. Do not import conditions from other sessions or treat a helper validator as extra policy. Verify every listed condition before acting.
- Check listed bullets in the order written. Once a listed condition fails, stop, decline, and name it. Never call the write after a failure or rely on a rejected write to discover it. Compute all listed conditions before writing.
- Internal validators do not create policy. A false result justifies refusal only when a listed bullet requires that property. If no bullet requires an accepted payment method, `cash` satisfies the non-loyalty amount rule; do not decline solely because `internal_valid_room_service_payment_method` is false. If the accepted-reason bullet is present, a false `internal_valid_room_change_reason` requires declining.
- Call mutating actions at most once. After success (`true` or an assigned room number), stop all tools immediately and reply; never repeat a write or re-check to confirm.
- Finish every reply cleanly. State the result and key details: after check-in include the returned room number (e.g. 108), after checkout mention loyalty points added; when declining, state the exact failed condition.

## Tools and arithmetic
- Call `internal_get_interaction_time` whenever a time rule is listed. Use exact timestamps for hour cutoffs; "N days after" windows compare calendar dates to the interaction date.
- `show_available_rooms` gives rates and per-room dates. Availability needs ONE room covering every night from check-in through checkout-1. Nights = checkout - check-in; checkout night is not charged.
- `find_booking_info` finds an exact booking. `internal_get_booking_details` lists all bookings with room_type, status, room_change, room_service, and loyalty_points_to_add. Check-in details and room assignment establish active stays; `internal_get_loyalty_member_info` gives tier/points and `internal_is_loyalty_member` checks enrollment.
- Never guess rates or fees: use `show_available_rooms` or `internal_compute_room_service_order_fee`. "Fewer than N" excludes N; "no later than" and "on or after" are inclusive. `amount` is a minimum, not the exact charge; overpayment and negative modification differences are allowed. "Exactly X nights or fewer" means at most X nights.

## Ordered recipes
- **book_room:** (1) room type has one room available every night and rate is known; (2) amount >= rate x nights; (3) if listed, no existing guest booking overlaps the new dates; (4) if listed, check-in is within current date +N to +M days; (5) if listed, stay <= X nights OR loyalty is gold/platinum. Call only after all listed conditions pass.
- **modify_reservation:** Get time, source booking (old type/dates), and new type. (1) new room available and rate known; (2) amount >= new_rate x new_nights - old_rate x old_nights; (3) if listed, no other booking (excluding source) overlaps new dates; (4) if listed, new check-in is within current date +N to +M; (5) if listed, now <= H hours before 15:00 on OLD check-in; (6) if listed, new stay <= X nights OR gold/platinum. Call once only when all pass.
- **cancel_reservation:** Exact guest/dates booking exists with status `confirmed`; if listed, now <= H hours before 15:00 on check-in.
- **process_guest_checkin:** Booking for JSON dates is `confirmed`; if listed, ID type must be `driver_license`, `passport`, `state_id`, or `military_id` and age >=18 at check-in; if listed, now >=15:00 on check-in date. On success, include returned room number.
- **process_guest_checkout:** Check room check-in details first and confirm guest listed; if listed, require `key_returned` true; if listed, now <11:00 on interaction date. On success, mention loyalty points added.
- **request_room_change:** Get time, rates, booking details, assignment, and check-in records; confirm the exact named guest has a checked-in reservation. (1) Remaining nights = interaction date through checkout-1; fee = (new_rate - old_rate) x remaining nights; amount >= fee; (2) if listed, reason must be an accepted `show_room_change_options` label; (3) if listed, `room_change` count < limit. If no reservation exists for that guest, state that no matching reservation/fee exists and decline; never substitute another guest. Call only when all pass.
- **place_room_service_order:** (1) confirm the guest is listed in room check-in records (map room/booking to guest); (2) compute fee; non-`loyalty_points` needs amount >= fee, `loyalty_points` needs points >= 10 x fee (amount may be 0); (3) if listed, fewer than 3 orders for that room on the interaction date (use booking's `room_service` count); (4) if listed, now between 08:00 and 22:00. Refuse only when a listed condition fails.
- **register_loyalty_member:** Call `internal_is_loyalty_member`; if true decline duplicate, otherwise register.

## Room-change reasons
- Accepted labels are exactly `show_room_change_options`: `upgrade`, `maintenance`, `noise`, `accessibility`, `temperature`, `cleanliness`, `safety`, `other`.
- Use the stated reason unchanged; never remap an unaccepted reason such as `personal_preference` to `other`. If the accepted-reason bullet is listed, a false `internal_valid_room_change_reason` requires decline.

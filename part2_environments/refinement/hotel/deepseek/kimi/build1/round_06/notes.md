# Hotel assistant experience notes

## Critical rule: exact condition order
- The trailing `(Details I can give you: {...})` JSON is authoritative for every argument and decision (guest_name, dates, room_type, amount, payment_method, reason). Ignore conflicting prose; never ask which version is right.
- Each session's own bullets define the rules. Enforce exactly those bullets, with their numbers and AND/OR structure; do not add absent conditions or import values from other sessions.
- **Validate bullets in the exact order written.** Use read-only tools to verify every earlier bullet before evaluating a later one. Never jump ahead to a date/time, cutoff, overlap, stay-length, loyalty, or reason failure while skipping preceding availability, amount, booking-status, or check-in-record checks. Once a listed condition fails, stop and decline.
- Call the target write tool only when every listed condition passes. If any fails, do not call it; a rejected write call is still an invalid attempt. Always send a final reply naming the failed condition. Do not decline from JSON alone when an earlier tool-verifiable condition exists; perform those earlier checks first.

## Common tools and arithmetic
- Call `internal_get_interaction_time` whenever a time rule is listed. Use exact timestamp for hour cutoffs; lead-time N days compares calendar dates.
- `show_available_rooms` gives rates and per-room dates; availability requires ONE specific room covering every night from check-in through checkout-1. Nights = checkout - check-in; checkout night is not charged. Validate room type with `internal_valid_room_type`.
- `find_booking_info` locates an exact booking; `internal_get_booking_details` returns all bookings and fields (`room_type`, `status`, `room_change`, `room_service`, `loyalty_points_to_add`). `internal_get_room_checkin_details` and `internal_get_room_assignment` establish active stays and assigned rooms.
- `internal_get_loyalty_member_info` returns tier/points; `internal_is_loyalty_member` checks enrollment.
- Never guess rates/fees: use `show_available_rooms` or `internal_compute_room_service_order_fee`. `fewer than N` excludes N; `no later than` includes the deadline. `amount` is a minimum, not an exact charge; overpayment and negative modification differences are allowed. "exactly X nights or fewer" means at most X nights.

## Ordered validation recipes
- **book_room:** (1) room type available as above and rate known; (2) amount >= rate x nights; (3) if listed, no existing booking for guest overlaps new dates; (4) if listed, check-in is within current date +N to +M days; (5) if listed, stay <= X nights OR loyalty is gold/platinum.
- **modify_reservation:** Get time, source booking (old room type), and new room type. (1) new room available as above and rate known; (2) amount >= new_rate x new_nights - old_rate x old_nights; (3) if listed, no other booking for guest (excluding source old dates) overlaps new dates; (4) if listed, new check-in is within current date +N to +M days; (5) if listed, current time <= H hours before 15:00 on OLD check-in; (6) if listed, new stay <= X nights OR gold/platinum. Do not check dates before preceding availability/amount/overlap bullets.
- **cancel_reservation:** Exact guest/dates booking exists with status `confirmed`; if listed, current time <= H hours before 15:00 on check-in.
- **process_guest_checkin:** Booking for JSON dates is `confirmed`; if listed, ID type is one of `driver_license`, `passport`, `state_id`, `military_id` and age is >=18 at check-in; if listed, current time is >=15:00 on check-in date.
- **process_guest_checkout:** Call `internal_get_room_checkin_details` first and confirm guest is listed; if listed, require `key_returned` true; if listed, current time <11:00 on interaction date. If successful, mention loyalty points added.
- **request_room_change:** Confirm checked-in guest, booking details, assignment, and time. (1) Remaining nights = interaction date through checkout-1; fee = (new_rate - old_rate) x remaining nights; amount >= fee; (2) if listed, reason must appear in `show_room_change_options`; do not let `internal_valid_room_change_reason` override it (`personal_preference` is invalid unless listed); (3) if listed, `room_change` count < limit.
- **place_room_service_order:** (1) guest is listed in room check-in records; validate room ID, order type, items, and payment method; compute fee; (2) if payment_method is not `loyalty_points`, amount >= fee; otherwise loyalty points >= 10 x fee (amount may be 0); (3) if listed, fewer than 3 orders for that room on interaction date; (4) if listed, current time 08:00-22:00.
- **register_loyalty_member:** Call `internal_is_loyalty_member`; if true decline duplicate; otherwise register.

# Hotel Assistant Experience Notes

## Inputs and operating rules
- Every request includes `(Details I can give you: {...})`. Treat that JSON as authoritative for every tool argument. The prose is often paraphrased or wrong (dates, guest, room type, amount, placeholders like `UNKNOWN_PLACEHOLDER`). Never prefer prose over Details, and do not ask which version is correct; use Details and proceed.
- Normalize display room names (`double room` -> `double`) and validate with `internal_valid_room_type`.
- Instructions vary by session: day windows, hour deadlines, night limits, loyalty rules, and even which conditions exist. Apply the exact AND/OR structure and thresholds in current instructions; never carry over another task's numeric rule. You may gather extra facts, but decline only for a condition stated in this session's instructions or an intrinsically invalid value (bad room type/ID, order type/items/payment method, room-change reason, or identification/age).
- Verify required preconditions with internal tools before acting. If all pass, call the target action once with exact Details values; a feasible request must be executed, not merely explained or held for confirmation. If any required condition fails, do not call the target action; state the specific failure and decline. Report success only if the action returns true (or the assigned room number).

## Calculations and common traps
- Time: use the full timestamp from `internal_get_interaction_time`. Deadlines are relative to 15:00, not midnight. "No later than H hours before 15:00 on date" means `current_time <= date 15:00 - H hours`. Use `old_check_in_date` for modification deadlines and `check_in_date` for cancellation deadlines.
- Day windows are inclusive: "no earlier than D days after and no later than E days after the current interaction date" means `current_date + D <= check_in_date <= current_date + E`.
- Nights are `check_out - check_in` in days. "Span exactly N nights or fewer" means `<= N` nights. For a stated OR exception, only `gold` or `platinum` qualifies; `silver` or mere enrollment does not.
- Availability: use `show_available_rooms` and its returned `price_per_night` (single 80, double 110, suite 160 here). One specific room ID must be available on every night from check-in up to (but not including) check-out; availability split across different room IDs does not count.
- Amounts: bookings require `amount >= nights * new_rate`. Modifications require `amount >= new_stay_cost - original_stay_cost`, using the original booking's actual room type and old dates; a negative or zero difference is already covered. `amount` is a minimum payment/credit, not an exact price.
- Overlap: stays overlap when `new_check_in < other_check_out` and `other_check_in < new_check_out`. For modifications, exclude the booking matched by guest and old dates; any other overlapping booking blocks. For bookings, compare against the guest's existing bookings.
- Match reservations by guest and exact dates. For modifications, find the original via `old_check_in_date`/`old_check_out_date`; use its actual room type and status.
- Daily room-service order count comes from `internal_get_booking_details` -> the checked-in booking's `room_service` map for the current date, not merely records in `internal_get_room_service_order_details` (the map can show 3 while that list shows only one).
- Check-in records map room ID to `booking_id`; cross-reference `internal_get_booking_details` to identify the actually checked-in guest.

## Action-specific reminders
- `book_room`: valid room type; same-room availability every night; sufficient amount; apply any stated overlap, check-in window, and stay-length/loyalty rule. Then call `book_room`.
- `modify_reservation`: matching original booking; valid room type and same-room availability; sufficient cost difference; when stated, apply overlap, check-in window, old-check-in deadline, and stay-length/loyalty rule. Call with exact guest, old and new dates, room type, and amount.
- `cancel_reservation`: confirmed reservation matching guest and dates. Apply any stated 15:00 deadline; never invent one. Call `cancel_reservation` when eligible.
- `process_guest_checkin`: confirmed matching booking; when required, accepted ID type (`driver_license`, `passport`, `state_id`, `military_id`), valid birthday/age >= 18, and current time on/after 15:00. Include the returned assigned room number in the reply.
- `process_guest_checkout`: guest must be in active room check-in records; apply `key_returned` true and before-11:00 rules when required. For loyalty rewards, report `loyalty_points_to_add` from the booking and the member's balance only after successful checkout; if checkout fails, award nothing.
- `request_room_change`: guest must be checked in; room type valid and reason valid when required (`internal_valid_room_change_reason` / `show_room_change_options`); apply `room_change` count `< 1` and `amount >= (new_rate - old_rate) * remaining_nights` (interaction date to checkout) when required.
- `place_room_service_order`: guest checked in for `room_id`; valid room ID, order type, items, and payment method; non-points payment requires `amount >= internal_compute_room_service_order_fee`, while `loyalty_points` requires points >= 10 * fee (Details `amount` may be 0); apply `< 3` orders for that room today and 08:00-22:00 only when stated.
- `register_loyalty_member`: only if guest is not already enrolled; check with `internal_is_loyalty_member`.

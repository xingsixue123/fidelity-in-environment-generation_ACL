# Hotel Assistant Experience Notes

## Inputs and operating rules
- Every request includes `(Details I can give you: {...})`. Treat that JSON as the authoritative source for every tool argument. The prose is often paraphrased or wrong (dates, guest, room type, amount, or placeholders such as `UNKNOWN_PLACEHOLDER`). Never prefer prose over Details, and do not stop to ask which version is correct; use Details and proceed.
- Normalize display room names (`double room` -> `double`) and validate with `internal_valid_room_type`.
- Instructions are task-specific: day windows, hour deadlines, night limits, loyalty rules, and even which conditions appear vary by session. Read and apply the exact AND/OR structure and thresholds in the current instructions; do not carry over another task's numeric rule. You may gather extra facts, but decline only for a condition present in this session's instructions or for an intrinsically invalid value (bad room type/ID, order type/items/payment method, or room-change reason).
- Verify all required preconditions with internal tools before acting. If all pass, call the target action once with the exact Details values and report success; a feasible request must be executed, not merely explained or held for confirmation. If any required condition fails, do not call the action; state the specific failure and decline.

## Calculations and common traps
- Time: use the full timestamp from `internal_get_interaction_time`. Deadlines are relative to 15:00, not midnight. "No later than H hours before 15:00 on date" means `current_time <= date 15:00 - H hours`.
- Day windows are inclusive: "no earlier than D days after and no later than E days after the current interaction date" means `current_date + D <= check_in_date <= current_date + E`.
- Nights are `check_out - check_in` in days. "Span exactly N nights or fewer" means `<= N` nights. The OR exception requires loyalty tier `gold` or `platinum`; `silver` or merely being enrolled does not qualify.
- Availability: use `show_available_rooms`. One specific room ID must be available on every night from check-in up to (but not including) check-out; availability split across different room IDs does not count. Rates are single 80, double 110, suite 160 per night.
- Amounts: for a booking, `amount >= nights * new_rate`. For a modification, `amount >= new_stay_cost - original_stay_cost`, using the original booking's actual room type; a negative or zero difference is already covered. `amount` is a minimum payment/credit, not an exact price.
- Overlap: stays overlap when `new_check_in < other_check_out` and `other_check_in < new_check_out`. For modifications, exclude the booking matched by guest and old dates; any other overlapping booking blocks the action. For bookings, compare against the guest's existing bookings.
- Match reservations by guest and exact dates. For a modification, locate the original booking by `old_check_in_date`/`old_check_out_date` and use its actual room type and status.
- Daily room-service order count comes from `internal_get_booking_details` -> the booking's `room_service` map for the current date, not merely the number of records in `internal_get_room_service_order_details` (the count can be 3 while that list shows only one).
- Check-in records map room ID to `booking_id`; cross-reference `internal_get_booking_details` to determine which guest is actually checked in.

## Action-specific reminders
- `book_room`: valid room type; same-room availability every night; sufficient amount; overlap, check-in day window, and stay-length/loyalty rule when stated. Then call `book_room`.
- `modify_reservation`: matching original booking; valid room type and availability; sufficient cost difference; no other overlapping booking; check-in day window, modification deadline, and stay-length/loyalty rule as stated. Call with the exact guest, old and new dates, room type, and amount.
- `cancel_reservation`: confirmed reservation matching guest and dates. Check the stated 15:00-based cancellation deadline if one appears in the instructions; do not invent an unstated numeric deadline. Call `cancel_reservation` when eligible.
- `process_guest_checkin`: confirmed matching booking; accepted ID type (`driver_license`, `passport`, `state_id`, `military_id`); birthday implies age >= 18; current time on/after 15:00. It returns the assigned room number—include it in the reply.
- `process_guest_checkout`: guest must be in active room check-in records; `key_returned` must be true when required; current time before 11:00 when required. If the user asks about loyalty rewards, report `loyalty_points_to_add` from the booking and the member's balance only after successful checkout; if checkout fails, do not award points.
- `request_room_change`: guest must be checked in; room type and reason must be valid (`internal_valid_room_change_reason` / `show_room_change_options`); prior `room_change` count must be `< 1` when stated; `amount >= (new_rate - old_rate) * remaining_nights` from the interaction date to checkout.
- `place_room_service_order`: guest checked in for `room_id`; valid room ID, order type, items, and payment method; for non-points payment require `amount >= internal_compute_room_service_order_fee`, while for `loyalty_points` require points >= 10 * fee (Details `amount` may be 0); fewer than 3 orders for that room today and time between 08:00 and 22:00 when stated.
- `register_loyalty_member`: only if the guest is not already enrolled; check with `internal_is_loyalty_member`.

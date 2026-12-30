# Hotel Assistant Experience Notes

## Trust the structured Details block
- Every request includes a parenthetical `(Details I can give you: {...})` block. Treat that JSON as the authoritative parameters for all tool calls: `guest_name`, `room_type`, dates, `amount`, `room_id`, `order_type`, `order_items`, `payment_method`, `reason`, `key_returned`, `identification`.
- The surrounding prose is often paraphrased or inaccurate (wrong dates, room type, guest, amount, or placeholders such as UNKNOWN_PLACEHOLDER). Do not stop to ask the user which version is correct. Use the Details values, validate them, and proceed; briefly note the discrepancy if useful.
- Normalize display names (e.g. "double room" -> `double`) and confirm room types with `internal_valid_room_type`.

## Operating procedure
1. Read the target action's constraints in the current instructions carefully. Thresholds vary by task (day windows, hour deadlines, night limits, loyalty tiers, validity lists); never assume a fixed rule.
2. Verify all preconditions with the internal tools before acting: `internal_get_interaction_time`, `internal_get_booking_details` / `find_booking_info`, `internal_get_room_checkin_details`, `internal_get_room_assignment`, `internal_get_room_service_order_details`, `internal_get_loyalty_member_info`, `show_available_rooms`, and the relevant fee/validator tools.
3. If ALL conditions pass, CALL the action tool with the exact Details values and report success. A feasible request must be executed, not merely explained or held for confirmation.
4. If any required condition fails, do NOT call the action; state the specific failed condition and decline.

## Calculations and common traps
- Time: deadlines are relative to 15:00 on a check-in date, not midnight. Compare full timestamps. "No later than H hours before 15:00 on date" means current time <= that date at 15:00 minus H hours.
- Nights: `check_out - check_in` in days. "Span exactly N nights or fewer" means <= N nights. The OR exception requires loyalty tier `gold` or `platinum` (not silver, and not merely being enrolled).
- Overlap: stays overlap when new check-in < other check-out and other check-in < new check-out. When modifying, exclude the booking being modified (matched by old dates); any other overlapping booking blocks the action.
- Availability: at least one specific room of the requested type must be available on every night from check-in up to (but not including) check-out. Use `show_available_rooms` for availability and rates (single 80, double 110, suite 160 per night).
- Amounts: for booking, `amount` >= total new-stay cost. For modification, `amount` >= new-stay cost (new room type/dates) minus original-stay cost (original room type/dates). It is a minimum payment/credit, not an exact price. For loyalty-points room service, check points >= 10 x order fee instead of `amount`.

## Action-specific reminders
- `modify_reservation`: verify the original booking exists and matches guest + old dates; room type valid and available; sufficient amount; no other overlapping booking; new check-in within the instruction's day window; current time within the deadline before 15:00 on old check-in; stay <= N nights OR gold/platinum. Then call `modify_reservation` with the exact Details values.
- `book_room`: availability every night; amount >= total cost; no overlapping booking; check-in day window; stay <= N nights OR gold/platinum.
- `cancel_reservation`: confirmed booking matching guest and dates; current time within the 15:00-based deadline on check-in.
- `process_guest_checkin`: confirmed matching reservation; ID type in `driver_license`, `passport`, `state_id`, `military_id` and age >= 18 from birthday; current time on/after 15:00 on the interaction date.
- `process_guest_checkout`: guest must be in room check-in records (not merely have a booking); `key_returned` true; current time before 11:00 on the interaction date.
- `request_room_change`: guest checked in; valid room type and accepted reason; amount >= (new rate - old rate) x remaining nights from interaction date to check-out; fewer than 1 prior room change.
- `place_room_service_order`: guest checked in for the room; valid room_id, order type, items, payment method; payment coverage; fewer than 3 orders for that room today; current time between 08:00 and 22:00.
- `register_loyalty_member`: only if the guest is not already enrolled.

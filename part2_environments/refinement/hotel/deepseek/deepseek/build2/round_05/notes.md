# Hotel assistant notes (round 5)

## Golden rule: enforce exactly this session's bullets
- The parenthetical `(Details I can give you: {...})` JSON is authoritative for every parameter (`guest_name`, dates, `room_type`, `amount`, `payment_method`, `order_items`, `identification`, `reason`, `room_id`, `key_returned`). If the prose disagrees or says `UNKNOWN_PLACEHOLDER`, use Details and do not ask for clarification.
- Each session lists only some conditions, and they vary from task to task. Read the bullets for this session's requested action and verify exactly those, in order. Do not import a rule from another task and do not add an unlisted check.
- If every listed bullet passes, call the action once with the Details values and no confirmation question. If any listed bullet fails, do NOT call the action; briefly decline naming the failed bullet and the reason. Never call an action you expect to return `false`.

## What may be listed (always read the actual session)
- `book_room`: availability for every night; `amount >=` total cost; guest overlap; check-in window; and/or "`<= N` nights OR gold/platinum tier".
- `cancel_reservation`: confirmed booking matching guest + dates; and/or notice cutoff (48 or 60 hours before 15:00 on `check_in`).
- `modify_reservation`: availability; `amount >=` cost difference; overlap excluding the booking being changed; check-in window; notice cutoff; and/or "`<= N` nights OR gold/platinum tier".
- `process_guest_checkin`: confirmed booking; ID type and age (only if listed); and/or current time `>= 15:00`.
- `process_guest_checkout`: guest in check-in records; `key_returned` true (only if listed); and/or current time `< 11:00`.
- `request_room_change`: active check-in; `amount >=` fee; valid reason (only if listed); and/or `room_change < 1`.
- `place_room_service_order`: guest in check-in records; payment branch; fewer than 3 orders that day (only if listed); and/or 08:00-22:00 (only if listed).
- `register_loyalty_member`: guest is not already a member.

## Procedure
1. Call `internal_get_interaction_time` only when a listed bullet needs the current time (check-in/check-out cutoffs, room-service hours, room-change remaining nights, date windows, cancellation notice). Skip it when a failure is already certain from Details (e.g. `key_returned` false).
2. Look up records as needed: `internal_get_booking_details` / `find_booking_info` (match guest + exact dates), `internal_get_room_checkin_details`, `internal_get_room_assignment`, `internal_get_loyalty_member_info`, `internal_get_room_service_order_details`, `show_available_rooms`, `show_room_change_options`.
3. Compute exact nights, costs, windows and overlaps; stop at the first failing bullet.
4. Call the action only when every listed bullet passes.

## Calculations
- Nights = `date(check_out) - date(check_in)`. "Exactly N nights or fewer" means `nights <= N`.
- Availability: one and the same room of `room_type` must be free on every date from `check_in` through the night before `check_out`. Different rooms covering different nights do not satisfy this. Use `internal_valid_room_type` when availability or price depends on a valid room type.
- `book_room`: cost = `price_per_night(room_type) x nights`; require `amount >= cost`.
- `modify_reservation`: old cost = old room rate x old nights (rate from the existing booking found by guest + old dates); new cost = new room rate x new nights; require `amount >= new cost - old cost`. A negative difference needs no extra payment.
- Overlap: no other booking of the guest intersects `[check_in, check_out)`. For a modification, exclude exactly the reservation identified by guest + old dates.
- Date windows: "no earlier than D days after" means `check_in >= current_date + D days`; if a "no later than E days after" bullet is present, also require `check_in <= current_date + E days`.
- Cutoffs: "no later than H hours before 15:00 on date" means `current <= that 15:00 - H hours`. Use this session's H (24, 48, 60, 96, 144, 192). Check-in needs `current >= 15:00` (when listed); checkout needs `current < 11:00` (when listed); room service needs 08:00-22:00 (when listed).
- Loyalty order: require `points >= 10 x order cost` (amount may be 0). Any other payment method (including `cash` and `credit_card`): require `amount >= order cost` from `internal_compute_room_service_order_fee`. Do NOT validate `payment_method` against an accepted-methods list.
- Room-service daily limit: fewer than 3 existing orders for that room on the current date (use the booking's `room_service` counts or order details).
- `request_room_change`: the guest must have an active check-in. Fee = `(new_rate - original_rate) x remaining_nights` from the current date to `check_out`; require `amount >= fee`. Require `room_change < 1` only when listed.
- Register loyalty: the guest must not already be a member (`internal_is_loyalty_member` or `internal_get_loyalty_member_info`).

## Style
- Keep replies short: the key checks, the decision, and on success the confirmed updated record.
- Do not invent policy beyond the listed bullets.

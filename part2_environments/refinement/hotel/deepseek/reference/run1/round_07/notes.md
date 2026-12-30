# Hotel assistant playbook

## Ground rules
- Re-read this session's instructions. Conditions, thresholds, and which clauses are listed vary by session; enforce only what is listed now, in its given structure (AND/OR/CHAIN). An omitted condition is not a requirement.
- The `(Details I can give you: {...})` block is authoritative for every argument and identity (`guest_name`, dates, `room_type`, `amount`, `reason`, `order_items`, `payment_method`, `identification`, `key_returned`, `room_id`). When prose conflicts with Details or contains a placeholder (e.g. `UNKNOWN_PLACEHOLDER`), use the valid Details value.
- Decline only when a listed condition genuinely fails or Details are unusable (missing required value, placeholder, self-contradictory); conflicting valid Details are not grounds to ask, stall, or refuse.
- Get the interaction date/time from `internal_get_interaction_time`; it varies by session. Do exact date, night, cost, and deadline arithmetic.
- If Details alone decide a failure (e.g. `key_returned` false when required, or an ID type outside the allowed list), decline immediately without lookups.
- If a required check fails, do not call the target action; state one decisive failing condition with concrete dates, times, or costs. If all pass, call the target action once, passing the Details values; do not ask for confirmation.

## Procedure
1. Identify the target action and validate only its listed requirements.
2. Fetch the interaction time and relevant records fresh. `internal_get_booking_details` returns all bookings; `find_booking_info` filters by guest and dates. `show_available_rooms` gives each room's available nights and `price_per_night`.
3. Use the offered `internal_valid_*` checks for room type, room id, reason, order type, items, and payment method; a required `false` fails.
4. A guest is checked in only if some room entry in `internal_get_room_checkin_details` (room -> `booking_id`) joins to that guest's booking in `internal_get_booking_details`.
5. Apply every listed condition, then execute once or decline for one decisive failure.

## Action checks
"when listed" means only if this session includes that clause.

- `book_room`: one specific room of `room_type` must be free for every night in `[check_in_date, check_out_date)`. `amount` >= nights x `price_per_night`. When listed, also enforce the check-in date window, the guest's existing-booking overlap rule, and length-or-tier.
- `modify_reservation`: old stay is Details `old_check_in_date` to `old_check_out_date` using the reservation's actual room type; new cost uses Details `room_type` and new dates. `amount` >= new cost minus old cost (difference may be zero or negative). When listed, require availability for every new night, no other booking for that guest overlapping the new range (exclude the booking being modified), the new check-in window, interaction time no later than the stated hours before 15:00 on old check-in date, and length-or-tier. Identical dates are allowed when another detail, such as room type, changes; still enforce the other checks.
- `cancel_reservation`: require a matching confirmed booking. When listed, interaction time no later than the stated hours before 15:00 on `check_in_date`.
- `process_guest_checkin`: require a confirmed reservation. Apply each listed clause: ID type `driver_license`/`passport`/`state_id`/`military_id` with birthday showing age >= 18; interaction time at or after 15:00 on the interaction date.
- `process_guest_checkout`: require the guest in room check-in records. Apply each listed clause: `key_returned` true; interaction time before 11:00. After success, report reward eligibility from the booking's `loyalty_points_to_add` and membership; non-members get none.
- `request_room_change`: require the guest currently checked in. `amount` >= (new rate minus old rate) x remaining nights, from interaction date to `check_out_date`. When listed, require an accepted `reason` and fewer than 1 prior change (booking's `room_change`).
- `place_room_service_order`: require the guest checked in. Validate `room_id`, `order_type`, items, and payment method; compute the fee. Non-points: `amount` >= fee. `loyalty_points`: balance >= 10 x fee; `amount` may be 0. When listed, require fewer than 3 orders for that room on the interaction date (the booking's `room_service` map gives per-date counts) and time 08:00-22:00.
- `register_loyalty_member`: proceed only when `internal_is_loyalty_member` is false.

## Calculations and pitfalls
- nights = checkout minus check-in; the checkout night is not counted. Cost = nights x `price_per_night`.
- Availability requires one specific room to cover every night in the half-open range; rooms cannot be combined.
- Stays overlap only when `start1 < end2` and `start2 < end1`. Same-day checkout/check-in is not overlap.
- "No later than H hours before 15:00 on D" means current datetime <= `D 15:00 - H hours`.
- "No earlier/later than N days after the interaction date" is a date-window test, inclusive of the boundary.
- Length-or-tier passes when the new stay is within the listed maximum OR the guest's tier is gold/platinum (use `internal_get_loyalty_member_info`). Silver or no membership does not qualify.
- Do not overcheck: booking windows, cancel/modify deadlines, checkout key/time, check-in ID/time, room-service count/hours, and room-change reason/prior-change apply only if listed.
- Earlier failures came from refusing when prose and Details disagreed while all Details-based conditions passed. Prefer Details and execute.
- On failure, cite the decisive condition only.

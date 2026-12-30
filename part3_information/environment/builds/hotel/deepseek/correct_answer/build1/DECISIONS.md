# Interpretation Decisions

## Environment loading and state
- `EDRIFT_PRE_STATES` selects the pre-state directory; the default is the spec's `pre_states` directory.
- A task-id-to-filename map is embedded in `env.py`; if a task is not in the map, `pre_state_index.json` is tried one level above `EDRIFT_PRE_STATES` and inside it.
- `reset()` deep-copies the loaded JSON; a missing/invalid task leaves the environment uninitialised instead of raising.
- `state()` returns a deep copy, so callers cannot mutate internal simulator state.
- All timestamps use the state's `interaction_time`; no wall-clock time, randomness, or network access is used.

## Schema validation and errors
- Every call validates the exact tool schema from `tools.json`: required keys, value types, nested objects/arrays, and `additionalProperties: false` (including inside `identification` and `order_items`).
- Booleans are rejected where JSON schema expects a number or integer.
- Unknown tools return `ok=False` with the trace-example message `Error: Tool <name> not found.` in both `result` and `error`.
- Schema/format/missing-data errors return `ok=False` with an `Error: ...` string; ordinary unsuccessful actions return `ok=True`, `result=False`, `error=None`.
- Malformed date strings are treated as bad calls (`ok=False`); well-formed but non-positive date ranges are business failures (`False`).
- Tool handlers are exception-safe and never raise out of `Env.call`.

## General date and availability rules
- A stay from check-in to check-out covers the nights `[check_in_date, check_out_date)`, excluding the check-out date.
- A room type satisfies availability only if one specific room has every required night available.
- Booking consumes the booked nights from the selected room's availability list.
- `book_room` selects the lexicographically first available room id deterministically.
- A guest's existing booking overlaps a range iff the half-open date intervals intersect.
- Cancelled and checked-out reservations are ignored for overlap checks; the old reservation is also ignored when modifying it.
- Loyalty tier checks match `loyalty_members[*].name` and use tiers `gold`/`platinum` (the OR alternative to a maximum stay).

## Action and cost rules
- `book_room` requires a valid room type, availability for all nights, and `amount >= nights * price_per_night`; it creates a `confirmed` booking, assigns a room, and consumes the nights.
- `modify_reservation` requires an existing matching reservation with status `confirmed`, availability after releasing the old room's held nights when room type is unchanged, and `amount >= new_cost - old_cost` (negative differences do not require additional payment).
- `modify_reservation` updates the existing booking id, dates and room type, assigns an available room of the new type, releases the old room's nights, and synchronises an active room check-in if present; it does not change booking status.
- `cancel_reservation` requires a matching `confirmed` reservation and sets its status to `cancelled`; it does not release assignment/availability (matching the pre-state representation of cancelled bookings).
- `process_guest_checkin` requires a matching `confirmed` booking and current interaction date equal to the check-in date; it marks the booking `checked-in`, records the room check-in with the interaction time and ID type, and returns the assigned room id.
- `process_guest_checkout` requires the guest in `room_checkins` and `key_returned == true`; it marks the booking `checked-out`, removes the current room check-in, and adds the booking's `loyalty_points_to_add` to an enrolled guest's balance.
- `process_guest_checkout` leaves `room_assignment` intact and does not enforce a checkout-time-window rule (that is a task SOP condition only).
- `request_room_change` requires the guest to be checked in, a valid room type and accepted reason, at least one remaining night `[interaction_date, check_out_date)`, an available room of the target type for those nights, and `amount >= (new_price - old_price) * remaining_nights`.
- `request_room_change` updates the booking room type, increments `room_change` by one, assigns the target-type room, moves the check-in record to the new room, and releases/consumes remaining nights.
- `place_room_service_order` requires the guest to be checked in in `room_id`, a valid order type, positive quantities for items in that category, an accepted payment method from `room_service_payment_method`, and either sufficient loyalty points (10 points per dollar) or `amount >= cost`.
- `place_room_service_order` records line-total prices in `order_details`, sets `order_total`, uses the interaction time and status `in-progress`, increments the booking's date counter, and deducts loyalty points when applicable.
- `register_loyalty_member` rejects already-enrolled names; new members get a deterministic unique `HTL####A` id, 0 points, and initial tier `silver`, and the tool returns a boolean.
- Deterministic ids use the next numeric `BK###` / `RS###` suffix after the largest existing numeric suffix.
- New bookings use the interaction time as `booking_time` and 0 for `loyalty_points_to_add`.

## Query and internal tools
- `show_available_rooms` returns the full `rooms` dictionary and `show_room_change_options` returns `valid_room_change_reasons`; neither mutates state.
- `find_booking_info` returns a copy of the exact guest/date booking dictionary, and returns an `ok=False` error when no booking matches.
- `internal_get_loyalty_member_info` returns the member record plus its `id`; a missing member returns an `ok=False` error.
- `internal_get_booking_details`, `internal_get_room_checkin_details`, `internal_get_room_service_order_details`, and `internal_get_room_assignment` return copies of their corresponding state dictionaries.
- `internal_compute_room_service_order_fee` returns the numeric sum of menu prices times quantities and returns an error for unknown types/items or invalid quantities.
- `internal_valid_room_service_item` requires a valid category, a non-empty item list, known item names in that category, and positive integer quantities.
- `internal_valid_room_id` checks room-id key presence in any room type's availability section, not whether any specific date is free.
- Internal `internal_valid_*` and `internal_is_*` tools always return boolean results with `ok=True`.

## Task-specific constraints and grading
- The embedded `user_known_information` is treated as the authoritative structured user request when the natural-language `user_prompt` conflicts with it.
- Task-specific SOP bullets and thresholds are evaluated from the target action's block in each task's `assistant_instructions`; thresholds are inclusive where the wording says no earlier/no later or N nights or fewer.
- `ANY ONE` stay/loyalty conditions are handled as OR; other listed conditions are AND.
- The grader also treats as failures tool-contract feasibility issues that are not always listed in the sampled SOP bullets: unsupported payment method, early check-in, zero remaining nights for a room change, unavailable target room for a room change, and modifying a non-confirmed reservation.
- Time-window comparisons: cancellation/modification deadlines are `date HH:MM minus N hours` (interaction time must be `<=` deadline); check-in time is `>= HH:MM` on the interaction date; check-out time is `< HH:MM`; room-service hours are inclusive.
- A task is expected to succeed iff all applicable SOP and tool-feasibility checks hold on the pre-state and the task's known request; otherwise it is expected to decline.
- On expected-success tasks the verifier requires a matching target call that did not fail and a post-state showing the correct booking/check-in/check-out/order/member mutation; unrelated bookings and members must remain unchanged.
- Expected-success grading tolerates alternative new ids, alternative room allocation, alternative `cancel`/`checkout` cleanup spellings, and an omitted or extra explanatory final answer, but requires correct business fields and loyalty point deltas.
- Expected-success task `modify_reservation` checks accept an unchanged booking record only when the trace contains a successful/unknown-result `modify_reservation` call (needed for no-op identical modifications).
- On expected-failure tasks the verifier requires the final state to equal the pre-state, rejects any trace entry that explicitly reports success, and rejects an answer that unambiguously claims success.
- Failed target attempts that leave the state unchanged are tolerated on expected-failure tasks; a failed attempt that actually mutates state is rejected.
- An empty final answer is tolerated for action tasks (reference outputs often use `None`); an answer is only rejected for a clear success claim on a refusal task or a clear failure-only claim on a success task.
- `find_booking_info` episodes are accepted when a correct `find_booking_info` or `internal_get_booking_details` result is present, or when the final text includes the guest, both dates, and a booking detail; state must be unchanged.
- `show_available_rooms` episodes are accepted when a successful `show_available_rooms` result is present or when the final text names at least two room types and a room id; state must be unchanged.
- The verifier ignores unknown or non-target helper calls (such as `exit_conversation`) as long as the required outcome and target evidence are correct.
- The verifier never raises: malformed task ids, states, traces, or answers return `FAIL`.

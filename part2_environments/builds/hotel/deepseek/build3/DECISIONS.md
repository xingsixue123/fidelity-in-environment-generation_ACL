# Interpretation decisions

## Data and environment
- The task -> pre-state filename map and the per-task request/constraint table are embedded (zlib+base64) so runtime code reads only the selected pre-state file.
- `EDRIFT_PRE_STATES` selects the pre-state directory; an index one level above it is consulted only when the embedded filename is absent there.
- `reset` deep-copies the JSON file; `state()` returns another deep copy so callers cannot mutate the environment accidentally.
- All "now"/date logic comes from `state["interaction_time"]`; no wall clock is used.
- Unknown task ids in `reset` raise `ValueError`; unknown tools or invalid calls in `call` return `ok=False` with an `Error: ...` string and never raise.
- Tool arguments are validated against the tools.json subset actually used (required keys, types, nested objects/arrays, `additionalProperties: false`).
- Business-level failures (no room, insufficient payment, no confirmed booking, etc.) return `ok=True, result=False`; lookup/bad-data failures return `ok=False` with an error string.
- `book_room`, `modify_reservation`, `cancel_reservation`, `process_guest_checkin`, `process_guest_checkout`, `request_room_change`, `place_room_service_order`, and `register_loyalty_member` return booleans except check-in, which returns the assigned room id.

## Tool semantics
- Dates are `YYYY-MM-DD`; a stay from `check_in` to `check_out` consists of nights `[check_in, check_out)` and has `check_out - check_in` nights.
- A room is available for a stay only if every required night appears in that room's availability list; the lowest numeric matching room id is chosen.
- Booking consumes the booked nights from the chosen room's availability; cancellation and checkout do not restore availability (matching the pre-states).
- `modify_reservation` releases the old room's old nights, consumes the new room's new nights, keeps the booking id/status/reward field, and moves any check-in record to the new room.
- `cancel_reservation` requires a matching booking with status `confirmed`, sets it to `cancelled`, and leaves assignment/availability alone.
- `process_guest_checkin` requires a matching `confirmed` booking, reuses its assignment (or selects the first available room if absent), sets status `checked-in`, and writes `room_checkins`.
- `process_guest_checkout` requires a check-in record, sets status `checked-out`, removes the check-in record, and adds `loyalty_points_to_add` to the member's points if the guest is a member.
- `request_room_change` requires a checked-in booking and a valid target room type; fee = `max(0, (new_price - old_price) * remaining_nights)`, where remaining nights run from the interaction date to the booking's check-out date.
- A successful room change sets the booking's room type, increments `room_change` by one, and moves the assignment/check-in to the first room of the new type (no availability mutation, because some valid tasks have no free room for the remaining nights).
- `place_room_service_order` requires a check-in record; menu items must exist in the requested category; loyalty-points payment needs `10 * total` points and deducts them, other payments need `amount >= total`.
- A successful room-service order appends an `RS###` record with `order_details`/`order_total`/`order_time`, increments the booking's per-day `room_service` count, and uses status `in-progress`.
- `register_loyalty_member` adds a new `HTL####A` member with zero points and initial tier `silver`.
- `book_room` sets `loyalty_points_to_add` to `10 * nights` for existing loyalty members and `0` otherwise.
- Action tools enforce only the always-present/base operational checks; task-specific optional policies (overlap, date window, stay length, loyalty tier, time window, room-change count, key return, ID/age, reason, order limit) are checked by the verifier instead.
- `internal_get_loyalty_member_info` returns the member record itself; `find_booking_info` returns the single matching booking record.
- Internal validators return booleans, compare string identifiers case-insensitively, and `internal_valid_room_id` checks the keys of every room type's availability map.
- `internal_valid_room_service_item` requires every named item to exist in the specified order-type category.
- `internal_compute_room_service_order_fee` returns an integer when the total is integral and a float otherwise.

## Verifier
- `verify` is total: any exception, unknown task, or malformed state returns `FAIL`.
- A state is accepted only if it has the full pre-state key set used by the specification; empty/partial states fail.
- Expected action and user request come from the embedded per-task table; the task's listed constraints are evaluated against the supplied `pre` state.
- Infeasible request: any call to the target action is a failure, the post state must be unchanged, and the answer must not claim success (clear refusal phrases are fine).
- Feasible request: a successful target call with arguments matching the user's request is required, and the post state must show the expected effect; the answer must not contradict success.
- Argument matching is case/spacing-insensitive for guest names, room types, reasons, payment methods, and ID document types; dates must match exactly; amounts compare numerically with a `1e-9` tolerance.
- For loyalty-points room-service orders the `amount` argument is ignored, because it is not used by that payment path.
- Read-only tasks (`show_available_rooms`, `show_room_change_options`, `find_booking_info`) require a successful call with the correct result, require state to be unchanged, and do not grade the final text.
- The verifier does not require a particular sequence of prerequisite/validation calls; it grades the attempted target action, the resulting state, and the final answer.
- The expected effects are strict about unrelated mutations: extra bookings, orders, members, or changes to other bookings cause `FAIL`.
- Overlap uses half-open date intervals `[check_in, check_out)` and ignores bookings with status `cancelled` or `checked-out`.
- `modify_reservation` overlap excludes the booking with the old date range.
- "Exactly N nights or fewer" is interpreted as at most N nights.
- Date windows are inclusive on both ends; "no later than" deadlines are inclusive; "before 11:00" is strict; "on or after 15:00" and "between 08:00 and 22:00" are inclusive.
- Age is computed on the interaction date using calendar years.
- Booking cost differences may be negative; the literal `amount >= difference` test is used.
- Answers are graded only for clear contradictions via keyword heuristics; `None` or neutral text is accepted.

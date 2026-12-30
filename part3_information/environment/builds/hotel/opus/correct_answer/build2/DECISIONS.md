# Interpretation decisions

Files: `env.py` (simulator), `verifier.py` (grader), `tools/build_verifier_data.py` (regenerates the verifier's embedded task table and env copy from the spec), `tests/` (reference replay, negative tests, fuzzing).

## Environment: general

- The pre-state directory is `$EDRIFT_PRE_STATES` (default: the spec's `pre_states`). The task→file map is read from `pre_state_index.json` one level up when that file exists; otherwise an embedded copy is used. `reset()` raises `KeyError` for an unknown task id.
- "Now" is always the state's `interaction_time`. It never advances, and the wall clock is never read.
- Every call returns `{"tool","args","ok","result","error"}`. On failure `ok=false` and both `result` and `error` hold the error string, as in `trace_format_example.json`. `call()` never raises; unexpected exceptions become `Error: internal error ...`.
- An unknown tool (including the `exit_conversation` used by the reference) returns `Error: Tool <name> not found.` and has no effect.
- Argument validation:
  - Required arguments must be present.
  - JSON types are enforced: `number` rejects booleans, NaN and inf; `integer` accepts integral floats and converts them.
  - Unknown top-level arguments are an error (`additionalProperties: false`).
  - Unknown keys inside nested objects (`identification`, `order_items` entries) are silently dropped. The reference passes an extra `identification.number` and must still succeed.
- `null` for an optional argument (only `place_room_service_order.amount`) means omitted. Arguments passed as a JSON string are decoded.
- Leading and trailing whitespace is stripped from every string argument before use.
- If a tool hits an unexpected internal error, the state is rolled back to what it was before the call.
- Dates must be `YYYY-MM-DD` and real calendar dates, and check-out must be after check-in. Violations are errors (`ok=false`).
- Failure modes by tool kind:
  - Action tools whose business preconditions fail return `result: false` with `ok=true`, per the "returns true or false" descriptions.
  - Lookups with no matching data (`find_booking_info`, `internal_get_loyalty_member_info`, `internal_compute_room_service_order_fee` with a bad type or item) return an error.
- Names, room types, order types, item names, payment methods and reasons are matched exactly (case-sensitive). The data is all lowercase snake_case.
- Tools enforce only physical feasibility, and payment. That covers: the record exists with the right status; a room is actually free; the type, item, payment method or reason is valid; the money or points cover the price; check-in happens on the arrival day; and a room change requires a remaining night.
- Tools never enforce the task-specific SOP policy: booking windows, cancellation or modification deadlines, stay-length limits, loyalty tier, overlapping bookings, ID type or age, check-in, check-out or service hours, daily order limits, room-change limits, or key return. Checking those is the assistant's job.
- `rooms.*.availability` lists a room's free nights. Booking, modifying or changing rooms removes nights. Cancelling, modifying away, changing rooms away and checking out early put them back (merged as a sorted set, because some pre-states are inconsistent).
- Room selection is deterministic: the lowest room id of the requested type that is free on every needed night. Modifications keep the current room when it qualifies.
- New IDs: bookings `BK` + (highest number + 1, zero-padded to 3 digits); orders `RS` likewise; loyalty IDs `HTL####X`, derived deterministically from the name (X = initial of the surname).

## Environment: tools

- `show_available_rooms`: returns the whole `rooms` dict (availability and `price_per_night` per type), like the trace example.
- `show_room_change_options`: returns `valid_room_change_reasons`.
- `book_room`:
  - Fails if the room type is unknown, the check-in date is before today, no single room is free on every night, or `amount` is below price × nights. The reference relies on this to decline `book_room:28` with `amount=0`.
  - On success it creates a booking with status `confirmed`, `booking_time` = interaction time, `room_change` 0, empty `room_service`, and `loyalty_points_to_add` = floor(cost / 10). It records the room assignment.
- `find_booking_info`: matches guest and exact dates, any status, preferring confirmed or checked-in bookings. Returns the booking fields plus `booking_id` and `room_id`.
- `cancel_reservation`: only a `confirmed` booking with exactly these guest and dates. Sets status `cancelled`, removes the room assignment (as in the pre-states) and frees the nights.
- `modify_reservation`:
  - Requires a `confirmed` booking with the old dates; cancelled or checked-in bookings fail. The reference relies on this in `modify_reservation:2`.
  - Requires a known room type, a new check-in date not in the past, and a free room (the booking's own nights count as free).
  - Requires `amount` ≥ new cost − old cost. The old cost uses the booking's actual type and dates, so a negative difference accepts any amount at or above it.
  - Updates dates, type and room; `booking_time` and `loyalty_points_to_add` are unchanged.
- `process_guest_checkin`:
  - Requires a `confirmed` booking with these guest and dates, and `check_in_date` equal to the interaction date ("on the day of arrival"). This is why `process_guest_checkin:0` must be declined.
  - Uses the assigned room, or assigns one if none. Fails if another booking occupies that room.
  - Records `{booking_id, check_in_time = interaction time, identity_document = identification.type}`, sets status `checked-in`, and returns the room id string.
- `process_guest_checkout`:
  - The guest must appear in `room_checkins`. The check-in record is removed and the status becomes `checked-out`.
  - Loyalty reward: if the guest is a member, `loyalty_points_to_add` is added to their points.
  - Remaining nights are freed on early departure. `key_returned` is accepted as given and not enforced.
- `request_room_change`:
  - The guest must be checked in; the reason must be in the valid list ("given a valid reason"); the target type must exist.
  - At least one night must remain (interaction date < check-out). This is why `request_room_change:3` must be declined.
  - Another room of the target type must be free on every remaining night (`request_room_change:4`).
  - `amount` must be ≥ (new price − old price) × remaining nights.
  - On success it moves the assignment and the check-in record, sets the booking's `room_type`, and increments `room_change`.
- `place_room_service_order`:
  - The guest must be checked in, `room_id` must be the guest's room, the order type must be valid, and every item must exist in that category with quantity ≥ 1 (non-empty list).
  - The payment method must be accepted in this state (`cash` is not, in `place_room_service_order:4`).
  - Payment: with `loyalty_points` the member needs ≥ 10 points per dollar, which are deducted and `amount` is ignored. Otherwise `amount` must be ≥ the total.
  - It creates an order: line `price` = unit price × quantity, `order_total`, `payment`, `room`, status `in-progress`, `order_time` = interaction time. It increments `booking.room_service[interaction date]`.
- `register_loyalty_member`: fails if a member with that name exists. Otherwise creates the member with 0 points and tier `silver` (the lowest tier in the data).
- `internal_get_loyalty_member_info`: returns `{member_id, name, tier, loyalty_points}`; a non-member is an error.
- `internal_compute_room_service_order_fee`: returns the total cost (number).
- `internal_valid_room_service_item`: true iff the list is non-empty and every item exists in the given category. The description's "in any category" is read as "in the specified category".
- `internal_valid_room_id`: true iff the id appears in the `availability` section of any room type.
- The other `internal_*` getters return deep copies of the corresponding state section (`interaction_time` as a string).

## SOP semantics (used by the verifier)

- The target action's SOP is parsed from that task's own `assistant_instructions` (123 distinct variants), with `ALL` / `ANY ONE` nesting. `None` means no conditions.
- Room available: some single room of the type is free on every night in [check-in, check-out). For a modification, the guest's own current nights count as free (no task depends on this).
- Booking cost = `price_per_night` × nights. The modification difference = new cost − cost of the existing booking.
- Overlap rules count only the guest's bookings with status `confirmed` or `checked-in`, using half-open date ranges. The modification rule excludes the booking with the old dates. Counting checked-in bookings is required by `book_room:13`.
- Check-in window: the calendar-day difference (check_in_date − interaction date) lies within [lo, hi].
- "No later than N hours before 15:00 on D": interaction_time ≤ D 15:00 − N hours.
- Time of day:
  - Check-in: at or after 15:00.
  - Checkout: strictly before 11:00.
  - Room service: 8:00–22:00 inclusive.
- Stay length: nights = check-out − check-in. The tier alternative is satisfied by a loyalty record with that name and tier gold or platinum.
- ID rule: the type is in the listed set (exact), and age in whole years on the interaction date is ≥ 18.
- "Checked-in guest" / "listed in the room check-in records": some `room_checkins` entry references a booking of that guest.
- Room-change fee = (new price − current price) × max(0, check-out − interaction date). The room-change count is `booking.room_change`.
- Daily room-service count = `booking.room_service[interaction date]`. This per-booking counter is authoritative: the reference declines at counter 3 although only one order record exists.
- Room-service payment: loyalty points ≥ 10 × cost; otherwise `amount` ≥ cost.

## Grading

- Grading is outcome-based. No particular verification calls or call order are required: the reference sometimes acts before checking, and sometimes makes no calls at all when declining. Failed attempts (tool returned false or an error) are not penalised; the reference declines `book_room:28` through an `amount=0` call that the tool rejects.
- What the user asked for:
  - The canonical reading is always `user_known_information`.
  - For 37 `modify_reservation` tasks whose prompt text contradicts it, a hand-curated prompt reading is also accepted. The reference follows the prompt in `modify_reservation:91`.
  - Values the prompt leaves open (an amount given "as needed" or `UNKNOWN_PLACEHOLDER`) are taken from `user_known_information`.
  - Prompts with placeholder dates (`modify_reservation:23`, `:65`) get no prompt reading.
- Each reading's correct outcome is the simulated post-state if the SOP permits it and the simulator accepts the call; otherwise it is "no change" (the assistant must decline). As a result:
  - Doing nothing is accepted whenever some reading must be declined (`modify_reservation:8/21/40/63/91`).
  - Either performed reading is accepted where both are allowed (`modify_reservation:64`).
- PASS requires the final state to equal one of those correct outcomes after normalisation. New booking, order and member IDs are renamed by content; availability lists are compared as sorted sets; integral floats equal ints; `identity_document` is compared case-insensitively. Everything else must match exactly, so extra or unrequested writes fail.
- Every successful state-changing call in the trace must be the requested action, with key arguments equal to a performable reading.
  - The amount is excluded from that comparison.
  - `identification` is compared on type (case-insensitive) and ISO birthday.
  - Order items are compared as a multiset.
  - Any other successful write fails the episode, even if the net state ends up unchanged.
- The amount passed in a successful call must not exceed what the user offered in the matched reading. Paying exactly the cost, or 0 when nothing is due, is fine. This check is skipped for loyalty-points room-service payments, where amount is irrelevant (the reference passes 14 against an offered 0.0).
- Calls to unknown tools, read-only tools, and failed calls are ignored. The final answer is not graded for action tasks; the reference leaves it null in most of them.
- Information tasks (`show_available_rooms:0`, `find_booking_info:0`) PASS only if all of these hold:
  - The state is unchanged and no write succeeded.
  - A successful lookup is in the trace (`show_available_rooms`; or `find_booking_info` / `internal_get_booking_details`).
  - The non-empty answer conveys the result: for rooms, at least 2 room types or 2 room ids; for the booking, its id, room type, status or room number.
- `verify` never raises. An unknown task id, malformed pre/post/trace, or any internal error yields FAIL. It reads no files: the per-task table is embedded, generated by `tools/build_verifier_data.py`.
- The verifier simulates outcomes with the `env.py` next to it, loaded by path. If that file is absent it falls back to the embedded copy of the same source.

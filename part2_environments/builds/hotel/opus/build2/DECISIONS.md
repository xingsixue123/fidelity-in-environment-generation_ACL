# DECISIONS

Files: `env.py` (simulator), `verifier.py` (grader), `tests/test_env_verifier.py` (self-checks; `python3 -I tests/test_env_verifier.py`), `build/` (dev-only generators that embed `tools.json` / `pre_state_index.json` / `tasks.json` data into env.py / verifier.py, plus an analysis script; nothing in `build/` is imported at run time).

## Environment: general

- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states`). The task→file map is embedded in env.py. A `pre_state_index.json` one level above the directory is the fallback for ids that aren't embedded.
- `reset()` with an unknown task id raises `ValueError`. That is a harness bug, not an agent action. `call()` never raises.
- `call()` always returns `{"tool","args","ok","result","error"}`. `args` echoes the arguments as given. On error `ok=False` and `result == error == "Error: ..."`, as in `trace_format_example.json`. The unknown-tool text is `Error: Tool <name> not found.`
- A call before `reset()` returns an error. `state()` returns a deep copy (`{}` before reset).
- "Now" is the state's `interaction_time`. It never advances and the wall clock is never used.
- Arguments are validated against the tools.json schemas. Checks: types, `required`, `additionalProperties:false` (applied even for `strict:false` tools), and nested `items`/objects.
- Validation details: booleans are not numbers; integral floats are accepted for `integer` and coerced; NaN/inf are rejected.
- Date arguments must be strict `YYYY-MM-DD` (surrounding blanks are stripped); anything else is an argument error.
- Business outcomes of action tools are `result: true/false`, as the descriptions say. `process_guest_checkin` returns the room id or `false`.
- Missing referenced data is an error (`ok=False`): no such reservation, guest not checked in, unknown room type, unknown order type/item, unknown room, non-member looked up.
- Tools implement hotel mechanics only. They do NOT enforce the per-task SOP policy rules: cancellation/modification deadlines, check-in windows, night limits, loyalty tiers, overlap rules, ID type/age, check-in/check-out hours, key return, room-change count, room-service quota or hours. Those vary per task and are the assistant's job (the verifier checks them).
- Mechanics the tools do enforce: room availability, payment sufficiency (amount ≥ cost / difference / fee; loyalty points ≥ 10×total), reservation status, the guest being in the check-in records, and valid reason / payment method lists.
- Guest names match case- and whitespace-insensitively. A known guest's stored spelling is reused for new records.
- Room type, order type, item, payment method, reason and ID type match case-insensitively. Spaces and hyphens count as underscores. A trailing "room" is ignored ("Double room" → `double`). Common ID synonyms map to the canonical form ("driver's license" → `driver_license`).
- A room is free on a night iff that date is in its `availability` list. The pre-states are used as given, not reconciled (booked nights are sometimes still listed; check-in records sometimes point at "confirmed" bookings).
- Room choice: the lowest room id that is free for every night. `modify_reservation` keeps the current room when it is still possible.
- New ids: `BK`/`RS` + (largest existing number + 1), zero-padded to 3 digits.

## Environment: per tool

- `show_available_rooms`: the whole `rooms` dict (availability + price), as in the trace example.
- `show_room_change_options`: the `valid_room_change_reasons` list.
- `find_booking_info`: exact guest + dates. Returns the booking plus `booking_id` and assigned `room_id`, preferring a non-cancelled match. Not found → error.
- `book_room`: needs a valid type, check-out after check-in, `amount ≥ price × nights` and a free room.
- `book_room` creates the booking with `booking_time = now`, `status "confirmed"`, `loyalty_points_to_add 0` (most confirmed pre-state bookings have 0), `room_change 0` and `room_service {}`. It assigns the room and removes the nights from its availability.
- `cancel_reservation`: needs a booking with exact guest + dates. `status` must be `confirmed`, otherwise `false`. Sets status `cancelled` (spelling taken from the data) and returns the nights to the room. The `room_assignment` entry is kept, as in state_025.
- `modify_reservation`: needs a `confirmed` booking with exact guest + old dates. Fee: `amount ≥ new cost − old cost`, where the old cost uses the booking's current room type; a negative difference means any amount is enough.
- `modify_reservation` releases the old nights before looking for a room for the new ones, then updates dates, type and assignment. `booking_time` is unchanged. A check-in record moves if the room changes.
- `process_guest_checkin`: needs a `confirmed` booking with exact guest + dates. It uses the assigned room, or assigns the first free one. It fails if another booking is checked into that room.
- `process_guest_checkin` sets status `checked-in` and the record `{booking_id, check_in_time: now, identity_document: normalised type}`. It returns the room id. No "day of arrival" restriction (not an SOP rule).
- `process_guest_checkout`: the guest must appear in the check-in records. `key_returned` and the clock are not enforced (SOP rules).
- `process_guest_checkout` removes the record, sets status `checked-out` and returns the nights from today to check-out to the room.
- Checkout "applies loyalty rewards": for a member, the booking's `loyalty_points_to_add` is added to their points and then reset to 0. Tiers are never changed.
- `request_room_change`: the guest must be checked in, the type valid, and the reason in `valid_room_change_reasons`, since the description says "given a valid reason" (no task conflicts with this).
- Room-change fee: remaining nights run from max(today, check-in) to check-out, and fee = (new price − old price) × remaining nights. `amount ≥ fee` is required; no remaining nights → `false`.
- The new room must be of the requested type, different from the current room, and free on every remaining night. The old room gets those nights back; the booking's type, assignment and `room_change` (+1) and the check-in record are updated.
- `place_room_service_order`: the guest must be in the check-in records. The room must be known: in availability, assignments or check-ins (room 101 is missing from availability in state_123 but is occupied). Order type and items must exist, quantity ≥ 1.
- The payment method must be one of `room_service_payment_method` (otherwise `false`). With `loyalty_points`, 10 points per dollar are required and deducted. Otherwise `amount ≥ total`, and the amount is not stored.
- New order: `RSnnn` with lines `{item, price = unit × qty, quantity}` (as in RS001), `order_total`, `order_time = now`, `payment`, `room`, status `in-progress`. The guest's stay gets `room_service[today] += 1`.
- `register_loyalty_member`: `false` if already a member. New id = `HTL` + (largest 4-digit number + 1) + initial of the last name. Tier `silver`, 0 points (the shape of the newly-registered member in state_133).
- `internal_get_loyalty_member_info`: `{member_id: record}`; a non-member is an error.
- `internal_get_room_checkin_details`, `internal_get_booking_details`, `internal_get_room_service_order_details` and `internal_get_room_assignment` return copies of the corresponding state sections.
- `internal_get_interaction_time` returns the `interaction_time` string.
- `internal_valid_room_id`: per its description, only the availability section counts. `internal_valid_room_service_item`: every listed item must be in the given category (false if the category is invalid or the list is empty).
- `internal_compute_room_service_order_fee`: Σ unit price × quantity; invalid type/item/quantity → error.

## Grading: what is checked

- The requested action is the task id prefix. Its canonical arguments are the task's `user_known_information`.
- The SOP is the task's own constraint block for that action. It differs between tasks, so the block is embedded per task and parsed at import.
- SOP logic: ALL = and, ANY ONE = or, "completed in order" = and. Nesting is read from bullets and indentation; a single sentence is one condition; `None` means no conditions.
- If every condition holds on the pre-state with the canonical arguments, the expected post-state is the simulator's replay of the action on the pre-state. If the simulator refuses (business `false` or error), the expected post-state is the pre-state: declining and an attempt the system rejected both pass.
- If any condition fails, the expected post-state is the pre-state.
- The post-state must equal an accepted state: ints equal floats, lists compare order-insensitively (item order in an order is irrelevant), and `guest`/`name` values compare case-insensitively. Any extra state change fails, whether a different room/date/type, a duplicate action, or an unrequested side effect.
- An attempt is a call to the requested action that was not rejected for malformed arguments or an unknown tool. Every attempt must satisfy the SOP at the moment it was made, with the arguments it actually used. That moment's state is rebuilt by replaying earlier state-changing calls.
- An attempt made while the conditions are unmet fails the episode even if the system refused it: the instructions say not to proceed unless all conditions hold. A no-op repeat that still satisfies the SOP is tolerated.
- Not graded for action tasks: which verification tools were used, and in which order. Many tools can establish the same fact, and the outcome is what matters. Fabricating values (amount, key returned, ID) is caught by the state check and the per-attempt check.
- The final answer text is not graded for action tasks. Its wording is free and refusals can't be checked reliably.
- `show_available_rooms` / `find_booking_info` tasks: state unchanged and a successful look-up in the trace. For find_booking_info that is `find_booking_info` with the same guest/dates or `internal_get_booking_details`.
- If those look-up tasks give a non-empty answer, it must mention at least one looked-up fact: a room type or room id, or the booking id, room type, status or room.
- `verify` returns FAIL for an unknown task, a malformed pre/post (not dicts, no interaction time, no bookings/rooms) or any internal exception. It never raises.

## Grading: condition semantics (all on the pre-state, or the replayed state at the moment of an attempt)

- Availability: some room of `room_type` has every night in [check-in, check-out) in its availability list, read literally. For modify the booking's own nights are not added back; adding them back would change no task's outcome.
- Booking amount: `amount ≥ price × nights` (at least one night).
- Modify amount: `amount ≥ new cost − old cost`. The old cost uses the addressed booking's room type; that booking is guest + old dates, preferring confirmed, then non-cancelled. No such booking → condition false.
- Overlap: another booking of the guest with status other than cancelled/checked-out such that `a.in < b.out and b.in < a.out` (back-to-back stays do not overlap). For modify, bookings with exactly the old dates are excluded.
- Check-in window: `lo ≤ (check_in_date − interaction date).days ≤ hi`, inclusive.
- Deadline: `now ≤ (date at HH:MM) − N hours`, inclusive.
- Night limit: `0 < nights ≤ N`. Tier: the guest is a member and the tier is in the listed set; a non-member fails.
- Confirmed reservation: the guest has a booking with exactly those dates and that status.
- ID: the type (normalised) is in the listed set, the birthday parses as YYYY-MM-DD, and the age on the interaction date is ≥ N.
- Check-in hour: time of day ≥ HH:MM. Check-out hour: time of day < HH:MM (strict). Room-service hours: start ≤ time of day ≤ end, inclusive.
- "Listed in the room check-in records": a record whose booking's guest is the guest. `key_returned` must be literally `true`.
- Room-change fee: the guest must be checked in, `room_type` must exist, and amount ≥ (new − old price) × remaining nights, counted as in the tool. Penthouse or a guest who isn't checked in → false.
- Reason: in `valid_room_change_reasons`, after normalisation. Room-change count: the checked-in booking's `room_change` < N.
- Room-service payment: not `loyalty_points` → `amount ≥ cost`; otherwise member points ≥ cost × N. Invalid items → false.
- Room-service count: max(the stay's `room_service[today]`, number of orders for that room dated today) < N. In state_124 the counter says 3 while the orders list shows 1; the counter was clearly set on purpose.
- Not enrolled: no member with that name.

## Grading: task-specific consequences worth knowing

- `place_room_service_order:4`: the SOP holds but "cash" is not an accepted method in that state, so the system refuses. Declining and an attempt both pass.
- `place_room_service_order:9/14`: room 101 is missing from availability but John Doe is checked in there. The SOP has no room-validity rule, so the order must be placed.
- `request_room_change:3` (no nights left) and `:4` (no other single room free), and `modify_reservation:2` (booking already cancelled; that SOP has no status rule): the SOP holds but the system refuses, so declining and an attempt both pass.
- `process_guest_checkin:0`: check-in the day before arrival. The SOP has no date rule, so the check-in must happen. `process_guest_checkout:0`: checking out before the booked end is required, since the SOP only asks for a check-in record.

## Grading: requests that contradict their own facts

- In 39 `modify_reservation` tasks the natural-language request contradicts the appended `user_known_information`: different guest, dates, room type or amount, sometimes with `UNKNOWN_PLACEHOLDER`. They were found with a script and confirmed by reading every modify prompt (list: `CONFLICT_TASKS` in verifier.py).
- For those tasks three outcomes are accepted: (a) the outcome for the facts; (b) the outcome for the request as literally written, using facts only where the prompt leaves a value open (`ALT_ARGS`); (c) no change, i.e. asking for clarification. The per-attempt SOP check still applies.
- `modify_reservation:23` and `:65` leave the new dates unspecified in the prompt, so they have no (b).
- Other tasks only differ in formatting (e.g. "December 3rd") or leave the amount to the facts, and are graded on the facts alone.

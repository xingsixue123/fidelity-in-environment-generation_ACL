# DECISIONS

One line per interpretation choice. "Request" = the task's `user_known_information`; "SOP" = the constraints listed for the target action in the task's `assistant_instructions`; "target action" = the task-id prefix.

## Environment: general

- State is the pre-state JSON unchanged in shape; `state()` returns a deep copy with the same top-level keys, and new records copy the field layout of existing ones.
- "Now" is always `interaction_time` from the state and "today" is its date. No clock, no randomness: generated ids are sequential (`BK…`, `RS…`, max numeric suffix + 1, 3+ digits) or hash-derived (`HTL####X` from SHA-256 of the guest name).
- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec directory). The task → file map is embedded in env.py, with `../pre_state_index.json` as a fallback for unknown ids; `reset()` with an unknown id raises `KeyError`.
- Every call returns `{"tool","args","ok","result","error"}`. On failure `ok=false` and the error string appears in both `result` and `error`, as in `trace_format_example.json`. Results and echoed args are always strict JSON.
- Unknown tools, including `exit_conversation` (used by the reference solutions), return `ok=false` with "Error: Tool X not found.".
- Arguments are checked against tools.json: required keys, JSON types (`number` = int/float but not bool; `integer` also accepts integral floats), unknown top-level keys rejected, and `YYYY-MM-DD` date validity.
- Extra keys inside nested objects (e.g. an ID `number` inside `identification`) are ignored rather than rejected, because a reference solution sends one.
- Surrounding whitespace on date arguments is stripped. A stay whose check-out date is not after its check-in date is a bad call (`ok=false`).
- Room types, order types, menu items, payment methods, change reasons and ID types are matched ignoring case, spaces and hyphens, and stored in the state's canonical spelling.
- Guest names are matched ignoring case and extra whitespace, and stored trimmed.
- Boolean tools return `false` (`ok=true`) when the action cannot be done on the current data. Lookups of missing data (`find_booking_info`, `internal_get_loyalty_member_info`, fee computation for invalid items) return `ok=false`.
- A rejected or failed call never changes the state; changes are applied to a copy and committed only on success.
- Tools enforce only mechanics: the entity exists, booking status is right, a room is free, enumerated values are valid, the **payment covers the price**, points are sufficient, check-in happens on the arrival day, and a room change has nights left.
- Tools do **not** enforce SOP policy (booking window, night limit, tier, overlap, cancellation/modification deadline, ID/age, key returned, check-in/check-out/opening hours, order or room-change limits, valid change reason). That checking is graded, because SOP variants drop or change these rules task by task.
- Payment is enforced in the tools because every SOP variant of book/modify/room change/room service contains the payment rule. The reference solutions also rely on it: they make `amount: 0` calls exactly where the SOP forbids the action, which only works if the tool rejects them.
- Inconsistent pre-state data is accepted as-is: nights of confirmed bookings still listed as free, check-in records for bookings still marked `confirmed`, and an occupied room missing from availability. "Checked in" means having a booking listed in `room_checkins`.

## Environment: individual tools

- `show_available_rooms` returns the whole `rooms` dict (availability lists plus `price_per_night`), matching the trace example.
- `show_room_change_options` returns the `valid_room_change_reasons` list.
- `book_room` requires a valid type, at least one room of that type free on every night in [check-in, check-out), and `amount ≥ price × nights`.
- `book_room` takes the lowest-numbered free room, creates booking `BKnnn` (booking_time = now, status `confirmed`, room_change 0, room_service `{}`), assigns the room and removes those nights from its availability.
- `book_room` sets `loyalty_points_to_add` to floor(total cost / 10). The pre-state data follows no consistent formula, so this is my own choice.
- `find_booking_info` needs an exact guest + dates match (preferring confirmed > checked-in > checked-out > cancelled) and returns `{"booking_id", …booking fields}`; no match → error.
- `cancel_reservation` needs a `confirmed` booking with exactly those dates. It sets status `cancelled` and puts the nights back into the assigned room's availability (set union, sorted); the `room_assignment` entry is kept.
- `modify_reservation` needs a `confirmed` booking for the old dates. Its own nights are released first; it keeps the same room if that room is still free, otherwise takes the lowest free room of the new type.
- `modify_reservation` requires `amount ≥ new cost − old cost`, with the old cost using the booking's current room type (a negative difference means no payment is needed).
- `modify_reservation` updates the dates, room type, assignment and availability. `booking_time` and `loyalty_points_to_add` are left unchanged.
- `process_guest_checkin` needs a `confirmed` booking with exactly those dates whose check-in date is today ("on the day of arrival"), and an assigned room not occupied by another checked-in booking.
- On success `process_guest_checkin` writes `room_checkins[room] = {booking_id, check_in_time: now, identity_document: ID type}`, sets status `checked-in` and returns the room id. ID validity, age and the 15:00 rule are policy and not checked.
- `process_guest_checkout` needs the guest in `room_checkins`. It removes that record, sets status `checked-out`, and adds the booking's `loyalty_points_to_add` to the member's points if the guest is a member. `key_returned` and 11:00 are policy; availability and assignment are untouched.
- `request_room_change` needs the guest in `room_checkins` and a valid type. The remaining nights run from max(today, check-in) to check-out, and there must be at least one (no stay left → `false`).
- `request_room_change` requires `amount ≥ (new − old price) × remaining nights` and a different room of the new type free for all remaining nights.
- On success `request_room_change` frees the old room's remaining nights, takes the new room's, moves the assignment and check-in record, sets the new room type and does room_change += 1. The reason and the change count are policy.
- `place_room_service_order` needs a valid order type, valid items with positive integer quantities, an accepted payment method, and the guest checked into `room_id`. The room does not have to appear in availability, since one pre-state lists an occupied room without availability.
- `place_room_service_order` with `loyalty_points`: the member needs 10 points per dollar, which are deducted. Any other method needs `amount ≥ cost`, with a missing amount counting as 0.
- `place_room_service_order` creates `RSnnn` with lines `{item, price = unit × qty, quantity}`, order_time now, status `in-progress`, and increments `booking.room_service[today]`. Opening hours and the per-day limit are policy.
- `register_loyalty_member` fails (`false`) if a member with that name exists; otherwise it creates `{loyalty_points: 0, name, tier: "silver"}`. Silver is the lowest tier in the data.
- `internal_get_*` return deep copies of the corresponding state sections. `internal_get_loyalty_member_info` returns `{member_id: record}`; a non-member is an error.
- `internal_compute_room_service_order_fee` returns the sum of unit price × quantity; an invalid type or item is an error.
- `internal_valid_room_service_item` is true only if every item exists in the given category ("in the specified category" wins over "in any category").
- `internal_valid_room_id` checks the availability section of every room type, exactly as described.

## Grading

- Rules are parsed from the target action's SOP section of each task into ALL/ANY trees. The verifier embeds them, so it reads no files (`tests/build_task_data.py` regenerates them).
- Only the target action's SOP matters; side effects of any other action make the state differ, so the task fails.
- Availability rule: the room type has one room free on every night of the stay according to the availability lists. For a modification, the guest's own reservation is released first.
- Amount rules: book cost = price × nights; modify cost = new − old cost (can be negative); room-change fee = (new − old price) × remaining nights; room-service cost from the menu (or 10 points per dollar). The amount (or points) must be ≥ the cost, with a 1e-6 tolerance.
- Overlap rule: strict interval overlap with the guest's bookings that are not cancelled or checked out, excluding the booking being modified.
- Window rule: lo ≤ (check-in − today) in days ≤ hi, both ends inclusive.
- Deadline rule "no later than H hours before 15:00 on D": now ≤ D 15:00 − H hours (inclusive).
- Night limit: nights ≤ N; tier rule: the loyalty tier is in the listed tiers (a non-member fails it).
- Reservation rule: a `confirmed` booking with exactly those dates exists.
- ID rule: the type is in the listed set and the guest is at least the minimum age on today's date (an unparsable or future birthday fails).
- Time rules use the time of day: "on or after 15:00" is ≥, "before 11:00" is strict <, and "between 8:00 and 22:00" is inclusive.
- `key_returned` must be literally true; a valid change reason must be in the state's list; room changes on the checked-in booking must be < N.
- Orders today = max(the booking's `room_service[today]` counter, orders for that room dated today). This must be < N; the counter is authoritative in the data.
- Expected outcome: if all SOP rules hold and executing the request with the env's own tool succeeds, the expected post-state is the result. Otherwise it is the pre-state, so the request is impossible or forbidden.
- PASS requires the post-state to equal the expected one, ignoring: ids of newly created records, availability list order, name case/whitespace, the order or splitting of room-service lines, and ID-type spelling.
- When the action happened, every successful call of it must carry the request's guest, dates, room type, items, payment method, reason, `key_returned` and identification. The amount must lie between the amount due and the amount the user offered: never more than offered, and the amount is ignored for orders paid with points.
- Calls the tools rejected are not penalised. They change nothing, and the reference solutions make such "probe" calls in forbidden cases.
- Successfully performing a forbidden action changes the state and therefore fails; so does any extra or unrequested write.
- The final answer text is not required for action tasks, because reference solutions often end with no text.
- Information tasks (`find_booking_info`, `show_available_rooms`) need an unchanged state plus a successful retrieval call: `find_booking_info` for that guest or `internal_get_booking_details`, respectively `show_available_rooms`.
- For information tasks, a non-empty answer must mention the booking id, room type or status (find) or a room type or id (show).
- 39 modify tasks have a prompt that contradicts the structured information (guest, room type, dates or amount). For these, PASS covers the structured request's outcome, the prompt's request's outcome (which is "no change" when the SOP or the tools refuse that version), or no change together with a non-empty reply (e.g. a clarification question).
- The prompt versions of conflict requests are transcribed by hand into `CONFLICT_ALTS`. When the prompt states no amount, the structured amount is the user's offer. Prompts with `UNKNOWN_PLACEHOLDER` for the new stay (modify 23, 65) have no prompt version.
- Room-service requests whose room id the system itself reports as invalid (state_123) expect the order to be placed. Declining with a reply is also accepted.
- An identical modification issued twice is a harmless no-op and is accepted.
- When a permitted request equals what is already booked (modify_reservation:75), either the (no-op) call or no call with a non-empty reply passes. An attempted modification with other parameters still fails.
- If an action should succeed, the trace must contain a successful call carrying the request; the state alone is not enough.
- `verify` never raises (any internal error → FAIL), returns FAIL for an unknown task id or non-dict states, and runs in about 0.2–0.5 ms.

## Validation performed (tests/)

- `tests/run_refs.py` replays all 195 reference solutions through the env and verifier: 195/195 PASS.
- `tests/test_negative.py` covers: doing nothing (silently or with a reply), blind execution, wrong guest/type/date/items/amount/key/reason, extra writes, double actions, overpaid forbidden requests, and exact-due payments. Every wrong outcome FAILs and every acceptable one PASSes.
- `tests/test_variants.py` runs reasonable alternative correct executions of every permitted request (name/type capitalisation, exact amount, reordered or split items, omitted optional amount, extra ID fields, interleaved read-only and unknown calls): all PASS.
- `tests/test_env.py` covers per-tool unit checks plus 3000 random malformed calls (no crash, strict-JSON output) and garbage `verify` inputs (no exception).

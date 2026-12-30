# DECISIONS

Interpretation choices, one per line. "Reference" means behaviour observed in `graded_examples.jsonl`. Files: `env.py` (simulator), `verifier.py` (grader), `test_env_verifier.py` (self-tests; `python3 -m unittest test_env_verifier`).

## General / environment plumbing

- "Now" is always the state's `interaction_time`; nothing reads the wall clock, and no tool changes the time.
- The task → pre-state map is copied into `env.py`; files are read from `$EDRIFT_PRE_STATES` (default: the spec `pre_states` dir). An unknown task id falls back to `../pre_state_index.json`, and `reset` raises `KeyError` if it is still unknown.
- `reset` raises only for an unknown task id. `call` never raises: unexpected internal errors become `ok=False` with an `Error: ...` string.
- A call record is always `{"tool","args","ok","result","error"}`; `args` is a copy of what was passed.
- A bad call (unknown tool, schema violation, missing data) returns `ok=False` and `result == error ==` an `"Error: ..."` string, like the trace example (`"Error: Tool no_such_tool not found."`).
- An action that is well-formed but cannot be carried out (e.g. reservation not found) returns `ok=False`, `result=False`, and an explanatory `error` string. The reference also reports failed actions as `ok=False/false`.
- `exit_conversation` (used by the original harness, seen in reference traces) is accepted as a no-op: `ok=True`, `result=None`. Every other name outside the 25 tools is unknown.
- Arguments are validated against `tools.json`: all required keys, no extra keys (`additionalProperties:false`), and JSON types. `number` excludes booleans and NaN/inf; `integer` accepts integral floats (2.0).
- Date arguments must be strict `YYYY-MM-DD` calendar dates. The regex also blocks the ISO-week forms that Python 3.11+ `fromisoformat` would accept.
- `check_out_date` must be after `check_in_date` for `book_room` and `modify_reservation`.
- Tools deliberately do NOT enforce the SOP preconditions (availability, payment sufficiency, booking windows, cancellation deadlines, tiers, ID type/age, time windows, key return, room-change limits, order limits); checking them is the assistant's job. This matches the reference, whose tools performed SOP-violating actions.
- Tools do reject what is impossible or malformed: unknown room type/room/menu item/order type, unaccepted payment method, missing reservation or check-in, non-positive payment amounts.
- Room choice is deterministic: the lowest room id (string order) of the type that is free on every needed night. The reference also picked 101 before 102 and 107 before 108.
- Freeing nights takes the sorted union with the room's availability list; occupying nights removes them from it.
- If a released room is missing from every availability map, it is re-added under the booking's room type.
- New booking id: `BK` + (largest numeric suffix + 1), zero-padded to at least 3 digits (BK002→BK003, BK1001→BK1002); new order id is `RS` + next number (3 digits).
- New bookings store `room_service: {}` (same structure as the pre-states); the reference wrote `0`, which the verifier treats as identical.
- `loyalty_points_to_add` = nights × rate for the guest's tier at booking time: silver 10, gold 25, platinum 50, non-member 0 (derived from all reference post-states).

## Tool semantics

- `show_available_rooms`: returns the whole `rooms` map (availability per room and `price_per_night` per type).
- `show_room_change_options`: returns `valid_room_change_reasons`.
- `book_room`: rejects an unknown room type, bad dates, or amount ≤ 0 (the reference rejected amount 0). It does not check that the amount covers the cost (the reference accepted 120 for a 160 stay).
- `book_room`: creates a `confirmed` booking with `booking_time` = now. If no room is free it still books with a `null` room assignment, as the reference did, so an availability violation stays visible in the state.
- `find_booking_info`: exact guest name and dates, any status (non-cancelled preferred); returns the booking record. Not found is an error (the spec says missing data → error; the reference returned `{}`).
- `cancel_reservation`: finds the booking by exact guest and dates (any status, as the reference). It deletes the booking and its `room_assignment` entry and gives the nights back to the room; check-in records are untouched (reference).
- `modify_reservation`: needs the guest's booking with the old dates. It rejects an unknown room type, bad dates, or amount ≤ 0 (reference rejected 0); the cost difference is not checked.
- `modify_reservation`: frees the old nights first, then assigns the lowest free room of the new type (or `null`). It sets the new type and dates, `booking_time` = now, `status` = `confirmed` (reference), and recomputes loyalty points; check-in records are untouched (reference).
- `process_guest_checkin`: needs a booking with exact guest and dates and an assigned room not occupied by another booking. It sets the status to `checked-in` and adds a check-in record (`booking_id`, `check_in_time` = now, `identity_document` = ID type), then returns the room id. ID type, age, date and time are not checked (reference).
- `process_guest_checkout`: uses the guest's check-in record; if there is none it falls back to any booking of the guest (reference). It deletes the booking and the check-in record and adds `loyalty_points_to_add` to the member's points. The `room_assignment` entry and availability are kept (reference); `key_returned` is not enforced.
- `request_room_change`: needs a checked-in guest, a valid room type, amount > 0, and a free room of the new type other than the current one for every night from today (or the check-in date, if later) to check-out−1.
- `request_room_change`: occupies those nights in the new room and frees the old room's nights from tomorrow on (reference). It moves the check-in record unchanged, updates `room_assignment` and `room_type`, and adds 1 to `room_change`. The reason and the fee are not enforced (reference).
- `place_room_service_order`: needs an existing room (availability, check-in or assignment), an accepted payment method, a valid order type, and known items with positive quantities. The amount and the guest/room relation are not checked.
- `place_room_service_order`: stores lines `{item, quantity, price = unit × quantity}`, `order_total`, `payment`, `status: in-progress` and `order_time` = now. It adds 1 to `room_service[today]` on the booking checked into (else assigned to) the room. Loyalty points are not deducted (reference).
- `register_loyalty_member`: rejects an already-enrolled name or a blank name. The id is `HTL` + `randint(1000,9999)` + an uppercase letter drawn from `random.Random(guest_name)`; this reproduces the reference ids HTL2453Z, HTL6355V and HTL4939T. New members get tier silver and 0 points.
- `internal_get_loyalty_member_info`: returns `{member_id: record}` for every member with that name; a non-member is an error (the reference returned ok=false).
- `internal_is_loyalty_member`, `internal_valid_room_type`, `internal_valid_room_change_reason`, `internal_valid_room_service_order_type`, `internal_valid_room_service_payment_method`: plain membership tests returning booleans.
- `internal_valid_room_id`: checks only the availability section, as its description says. A fully booked room removed from every availability list is therefore "invalid" here, but it is still a valid room for orders.
- `internal_valid_room_service_item`: true iff the order type exists and every listed item is on that category's menu (non-empty list).
- `internal_compute_room_service_order_fee`: sum of unit price × quantity; an unknown type or item, or a non-positive quantity, is an error.
- The `internal_get_*` read tools return deep copies of the corresponding state sections; `internal_get_interaction_time` returns the ISO string.

## Grading: what the expected outcome is

- The requested action is the task-id prefix. The verifier evaluates it with the user's values (`user_known_information`) on the given `pre` state.
- The SOP of the requested action is taken from that task's own `assistant_instructions`: its parameters (night limits, hour limits, windows, ages, times) differ per task. The SOP blocks and user values are embedded in `verifier.py`, so it does no file I/O.
- The SOP text is parsed into ALL/ANY trees (nested bullets by indentation; a single unbulleted line = one condition). Unrecognised condition text would be ignored, but every text in tasks.json is recognised.
- If every SOP condition and every implicit feasibility condition holds, the expected post-state is the pre-state with the action applied once with the user's values. Otherwise the expected post-state is the pre-state unchanged (the assistant must decline).
- Availability: some room of the requested type has every night from check-in to check-out−1 in its availability list. For `modify_reservation`, the guest's own old nights count as free (they are released by the modification).
- Booking cost = `price_per_night` × nights. The modify difference = new type price × new nights − old type price × old nights; a negative difference is satisfied by any amount.
- Overlap rules: other bookings of the same guest (exact name) whose ranges overlap with strict inequalities, so back-to-back stays are fine. Cancelled bookings are ignored; `modify_reservation` excludes the booking being modified.
- The check-in window is inclusive in whole days: min ≤ (check_in_date − interaction date) ≤ max.
- "No later than H hours before HH:MM on <date>" is inclusive: now ≤ date HH:MM − H h. The reference confirms this on `modify_reservation:68`, where now equals the deadline exactly.
- "N nights or fewer" is inclusive. The tier condition is true only for loyalty tier gold or platinum (non-members fail).
- ID condition: the type is in the listed set and the age in whole years on the interaction date is ≥ N; an invalid birthday fails.
- Time-of-day conditions: check-in "on or after 15:00" (≥), checkout "before 11:00" (<), room service "between 8:00 and 22:00" (inclusive both ends).
- Checked-in means the guest's name is on the booking referenced by a `room_checkins` record.
- Room-change fee = (new type price − current type price) × max(0, check_out − interaction date in nights); the room-change count is the checked-in booking's `room_change`.
- Room-service payment: for a non-points method, amount ≥ order cost. For `loyalty_points`, the guest must be a member with points ≥ cost × the stated points-per-dollar (10).
- Orders today for the room = the larger of the checked-in booking's `room_service[today]` counter and the number of orders recorded for that room today.
- `not_enrolled`: no loyalty member has exactly that name.
- Implicit condition, `book_room`: the room type exists and check-out is after check-in.
- Implicit condition, `modify_reservation`: the old reservation exists and is `confirmed`, the new type exists, and the dates are valid.
- Implicit condition, `cancel_reservation`: a `confirmed` reservation with those exact dates exists.
- Implicit condition, `process_guest_checkin`: a `confirmed` reservation with an assigned, unoccupied room exists. The interaction date must equal the check-in date, because the tool processes check-in "on the day of arrival"; the reference declined `process_guest_checkin:0` one day early.
- Implicit condition, `process_guest_checkout`: the guest is checked in.
- Implicit condition, `request_room_change`: the guest is checked in, the room type exists, at least one night remains (the reference declined a change on the checkout day), and some other room of that type is free for the remaining nights.
- Implicit condition, `place_room_service_order`: the payment method is in `room_service_payment_method` (the reference declined `cash` when it was not accepted), the room exists and is the guest's checked-in room, and the order type and items are valid.
- Implicit condition, `register_loyalty_member`: the name is non-blank.

## Grading: comparison of states

- PASS for a required action needs all of the following. (a) At least one successful call of the requested tool in the trace; a state change with no such call FAILs, as in the reference. (b) Every successful call of that tool used the user's values. (c) `post` equals one acceptable expected state.
- PASS for a declined action needs no successful call of the requested tool, and `post` equal to `pre`. Failed or erroring attempts are ignored, as in the reference.
- Any other state change FAILs: extra bookings, registrations, orders, or a modified `interaction_time`.
- Ids of records created during the episode (bookings, orders, loyalty members) are free; new records are compared as multisets by content. Records that existed in `pre` are compared under their own ids, so cancel+rebook instead of modify FAILs.
- Any room that was free for all needed nights is accepted as the assignment, with availability consistent with that choice. `null` is expected only when no room was free.
- Normalisation: availability lists are compared as sorted sets; integral floats equal ints; `room_service` `0`/`null`/`{}` are equivalent.
- Order lines are compared aggregated per item (a split `cheesecake 1 + cheesecake 1` equals `cheesecake 2`; the reference passed this).
- `room_assignment` entries of bookings that no longer exist may be kept or dropped (the reference keeps them on checkout).
- Accepted alternatives where implementations reasonably differ: cancellation may delete the booking or set status `cancelled`; a modified booking's `booking_time` may be now or unchanged.
- More accepted alternatives: a room change may also free tonight in the old room; a points-paid order may or may not deduct cost × 10 points.

## Grading: argument checks on successful calls

- Amounts must equal the user's amount numerically (240 = 240.0, but 240.01, 331, 2401 or 59.99 FAIL; paying more than the user offered is wrong), with one exception below.
- Exception: for room-service orders paid with `loyalty_points` the amount is not compared, because no money is charged.
- Dates must be the same calendar dates. Room type, reason, order type and payment method are compared case-insensitively after trimming. Guest names are compared case- and whitespace-insensitively in the trace (the state check stays exact).
- `order_items` are compared as aggregated item → quantity multisets. Identification must have the same type (case-insensitive) and the same birthday. `key_returned` must be the same boolean.

## Grading: read-only requests (`show_available_rooms`, `find_booking_info`)

- The state must be unchanged (an extra registration FAILs, as in the reference). With no final answer, PASS iff the matching read tool was called successfully (`find_booking_info` or `internal_get_booking_details` for the booking task).
- A final answer must not contradict the data. For rooms: every date the answer presents as available for a room id must be in that room's availability ("A to B" ranges are inclusive; dates after words like "booked", "unavailable" or "except" are ignored). Unknown room numbers and wrong per-night prices FAIL.
- For the booking: the status must not be misstated (e.g. "not checked in" or "status confirmed" for a checked-in guest, "cancelled"); a mentioned room type must include the right one.
- Booking dates: dates must lie within the stay, the booking date or the room-service dates, and a stated check-in/check-out pair must be the right one.
- An answer with no substantive content PASSes only if the read tool was called. Claiming the booking does not exist (with no correct details) FAILs.

## Robustness

- `verify` never raises: any malformed input or internal error yields "FAIL"; an unknown task id also yields "FAIL". The verifier is pure computation on its arguments, about 0.1 ms per episode.
- Agreement with `graded_examples.jsonl`: 584/584. The decisive rules (trace must contain the successful call; payment-method, arrival-day and remaining-night conditions) were each derived from specific reference verdicts, not tuned per example.
- Every task has at least one reference-PASS example, except `book_room:6`, and those examples match the verifier's allow/decline decision. `book_room:6` is declined by its 7–30 day window, which is consistent with its FAIL examples.

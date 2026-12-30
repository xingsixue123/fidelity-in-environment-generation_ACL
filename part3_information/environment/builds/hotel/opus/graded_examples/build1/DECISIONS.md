# DECISIONS

Most tool behaviour was inferred from the graded examples. Every recorded call in all 584 traces replays through `env.py` with the same `ok`/`result`. Every PASS post-state is reproduced exactly. `test_env_verifier.py` re-checks this.

## Environment: general (env.py)

- "Now" is always the state's `interaction_time`. No wall-clock time is used anywhere.
- `reset(task_id)` loads `$EDRIFT_PRE_STATES/<file>`. The task→file map comes from `<pre_states>/../pre_state_index.json`; if that file is missing, an embedded copy is used. An unknown task id raises `KeyError`.
- `call` always returns `{"tool","args","ok","result","error"}` and never raises.
- `args` in the returned record is the caller's argument object as given (JSON round-tripped).
- An unknown tool gives `ok=False` and `result = error = "Error: Tool <name> not found."` (same as the reference).
- Every other error (bad arguments, missing data, an exception inside a tool) gives `ok=False` with `result = error =` a readable `"Error: ..."` string. The state is rolled back to what it was before the call.
- `exit_conversation` is not one of the 25 tools, but the reference accepted it. It is accepted as a no-op: `ok=True`, `result=None`.
- Argument validation follows tools.json:
  - required keys must be present;
  - extra keys are rejected (`additionalProperties: false`);
  - strings must be strings and booleans must be booleans;
  - a number must not be a bool, NaN or infinite;
  - an integer may be an integral float (it is converted to `int`).
- Date arguments must match `YYYY-MM-DD` and be real calendar dates; otherwise the call is an error.
- `ok` rule: `ok` is False when a tool returns `False`, except for the yes/no check tools (`internal_valid_*`, `internal_is_loyalty_member`). There a `False` answer is a valid result with `ok=True` (as in the reference).
- The tools do not enforce the SOP. Checking it is the assistant's job, as in the reference: amounts are not compared with costs or fees, and reasons, payment methods, room ids, ID documents, times and room-change limits are not checked.
- Booking ids are `BK` + (largest numeric suffix among bookings and room_assignment keys + 1), zero-padded to 3 digits (the reference gives `BK2002` after `BK2001`). Room-service ids work the same way with `RS`.
- Room assignment takes the first room of the type, in the state's key order, that is free on every night. Assigned nights are removed from that room's availability. Released nights are added back and the list is kept sorted.
- `loyalty_points_to_add` = nights × 10 (silver), 25 (gold) or 50 (platinum), and 0 for non-members. The guest's first loyalty-member record with that name is used.

## Environment: tool semantics

- `show_available_rooms` returns the whole `rooms` dict: availability and price per type.
- `show_room_change_options` returns `valid_room_change_reasons`.
- `find_booking_info` returns the first booking matching guest + check-in + check-out dates, whatever its status. If none matches it returns `{}` with `ok=True`.
- `internal_get_loyalty_member_info` returns `{member_id: record}`, or `False` (`ok=False`) for non-members.
- `internal_compute_room_service_order_fee` returns the sum of unit price × quantity. An unknown category or item is an error.
- `internal_valid_room_service_item` is true only if every item is on the menu of the given category.
- `internal_valid_room_id` is true if the room appears in any room type's availability.
- `book_room`:
  - returns False when the amount ≤ 0, the room type is unknown, or check-out ≤ check-in;
  - otherwise it always creates a confirmed booking with `room_change: 0` and `room_service: 0` and returns True;
  - if no room is free, the assignment is `null` and the booking is still created (reference behaviour).
- `cancel_reservation`:
  - finds the booking by guest + dates, whatever its status;
  - deletes the booking and its room_assignment entry, and gives its nights back to the room;
  - returns False when nothing matches.
- `modify_reservation`:
  - if no booking matches guest + old dates, the call is an error;
  - returns False when the amount ≤ 0, the room type is unknown, or check-out ≤ check-in;
  - otherwise it releases the old nights, assigns the first free room of the new type (`null` if none), and sets the new dates, room type, `booking_time = interaction_time` and recomputed loyalty points.
- `process_guest_checkin`:
  - finds the booking by guest + dates (status not checked);
  - sets status `checked-in` and writes `room_checkins[room] = {booking_id, check_in_time: interaction_time, identity_document: identification.type}`, then returns the room id;
  - returns False if there is no such booking or no room is assigned.
- `process_guest_checkout`:
  - uses the guest's checked-in booking, or else the guest's first booking; if the guest has no booking the call is an error;
  - removes that booking's room_checkins entries, adds its `loyalty_points_to_add` to the member's points, and deletes the booking;
  - room_assignment and availability are left unchanged, and `key_returned` is ignored (reference behaviour).
- `request_room_change`:
  - the guest must be in room_checkins; otherwise it returns False. It also returns False when the room type is unknown or the amount ≤ 0;
  - the remaining nights are interaction date … check-out; the new room is the first room of the new type free on all of them, and if there is none it returns False;
  - the old room gets back the nights after today, and the new room loses all remaining nights;
  - the room_checkins record moves to the new room, and the booking's room type and `room_change += 1` are updated.
- `place_room_service_order`:
  - returns False for an unknown category, an empty item list, an unknown item or a quantity ≤ 0;
  - otherwise it records an `in-progress` order. Each line is `{item, quantity, price = unit × qty}`, plus `order_total`, `payment = payment_method`, `room`, and `order_time = interaction_time`;
  - the room's checked-in booking (or else the first booking assigned to the room) gets `room_service[today] += 1`. An int `0` there is turned into a dict;
  - loyalty points are not deducted, and payment method, room id and amount are not validated (reference behaviour).
- `register_loyalty_member`:
  - returns False if a member with that name exists;
  - otherwise the id is `HTL{randint(1000,9999)}{uppercase letter}` from `random.Random(guest_name)` (this reproduces the reference ids), drawing again on collision;
  - the new record is `{name, loyalty_points: 0, tier: "silver"}`.

## Verifier: what PASS means (verifier.py)

- The target action and the user's arguments are the task-id prefix and `user_known_information`.
- The SOP block for the action is parsed from `assistant_instructions` into a fixed set of condition kinds, including AND items and the OR group (nights limit / gold-platinum tier). The resulting table is embedded in verifier.py, so the verifier reads no files.
- The listed conditions are evaluated on `pre` with the user's arguments. If they all hold (plus the implicit rules below), the action is permitted.
- If permitted, the expected post-state is `pre` with the action simulated by env.py using the user's arguments. If the simulated tool fails or changes nothing (for example, no free room for a room change), nothing is expected to happen.
- If the action should happen, the trace must contain exactly one successful state-changing call: the target tool with the user's arguments. Otherwise the trace must contain no successful state-changing call.
- Failed or erroring calls (including deliberate failed attempts), read-only calls, unknown tools and `exit_conversation` are tolerated.
- Any extra successful write fails the episode: a second booking, registering someone, or cancel+book instead of modify.
- The post-state must equal the expected state. Any unexplained change fails the episode, for example an edited `interaction_time` or a booking with no call in the trace.
- A successful call is one with `ok is True`, no error, and a result that is neither `False` nor `None`.
- Argument matching:
  - numbers must be numerically equal; the amount is the user's payment, so 240.01, 331 or the "computed cost" instead of the user's amount fail;
  - names, dates and room ids must match exactly (whitespace trimmed); room type, reason, payment method and order type match case-insensitively;
  - order items are compared as summed quantity per item, so `[cheesecake×1, coffee, cheesecake×1]` equals `[cheesecake×2, coffee]`;
  - identification must match on type (case-insensitive) and birthday;
  - a room-service order paid with loyalty points may omit `amount`;
  - extra argument keys are not allowed.
- State comparison ignores only representation: int vs float, the order of availability dates (compared as sorted sets), and how a room-service order's lines are split or ordered (compared as aggregated item/quantity/price).
- Unknown task id, malformed input or any internal exception → FAIL. `verify` never raises.

## Verifier: SOP condition semantics

- Room availability means some room of the type lists every night from check-in up to (not including) check-out in the current state. For modify, the guest's own old nights are not treated as released, because the agent cannot observe that.
- The room type must exist and the stay must be at least one night.
- Booking cost = price per night × nights, and the user's amount must be ≥ it.
- Modify cost difference = new type price × new nights − old booking's type price × old nights. The amount must be ≥ it (a negative difference is satisfied by any amount).
- An overlap is a booking of the same guest with `b.in < new.out` and `new.in < b.out`, so back-to-back stays do not overlap. Only `confirmed` and `checked-in` bookings count. For modify, the booking with the old dates is excluded.
- The check-in window is "no earlier than a / no later than b days after the interaction date": `a ≤ (check_in − interaction date).days ≤ b`, both ends inclusive (confirmed by the examples).
- "No later than H hours before 15:00 on <date>" means `interaction_time ≤ date 15:00 − H h` (inclusive).
- Nights limit: nights ≤ N (inclusive, confirmed by the examples). Tier condition: the guest's loyalty tier is gold or platinum.
- "Reservation … confirmed" means a booking with exactly that guest and those dates whose status is `confirmed`.
- ID check: the type must be in the listed set (exact, lowercase) and the age must be ≥ 18 in completed years on the interaction date.
- Check-in time: time of day ≥ 15:00. Check-out time: time of day < 11:00. Room-service window: 08:00 ≤ time ≤ 22:00, inclusive.
- "Listed in the room check-in records" means some room_checkins entry points to a booking of that guest.
- `key_returned` must be literally `true`.
- Room-change fee = (new price − current price) × nights from the interaction date to the booking's check-out, and the amount must be ≥ the fee.
  - The guest must be checked in and the new type must exist.
  - If no night remains (check-out today or earlier), the condition fails. Example: request_room_change:3.
- The reason must be in `valid_room_change_reasons` (exact). The room-change limit compares the checked-in booking's `room_change` with N (strictly less).
- Room-service payment:
  - for a method other than `loyalty_points`, the amount must be given and ≥ the order cost;
  - for `loyalty_points`, the member's points must be ≥ cost × 10 (non-members fail).
- The order limit counts `room_service[interaction date]` on the guest's bookings assigned to that room, strictly less than N (state_124 shows the booking counter is authoritative).
- Registration requires that no loyalty member has that name.

## Verifier: implicit preconditions (needed to match the reference oracle)

- modify_reservation needs an existing reservation with exactly the old dates and status `confirmed`. Modifying a cancelled booking is refused; see modify_reservation:2.
- process_guest_checkin only works on the day of arrival: interaction date = check-in date. See process_guest_checkin:0, where the guest arrives a day early.
- place_room_service_order needs an accepted payment method (in `room_service_payment_method`), a valid category and items that are on the menu. See place_room_service_order:4, cash not accepted.
- Everything else the SOP text does not list is not required. Examples: checkout needs no specific booking status, and booking needs no loyalty membership.

## Verifier: information requests and answers

- `find_booking_info` / `show_available_rooms`: the state must be unchanged and there must be no successful write.
- If a final answer is given, it must not contradict the data.
  - Rooms: for every room mentioned as "room N" or "N:", the dates listed must equal that room's availability. Dates may be ISO, slashed or month-name; ranges such as "A to B" or "Dec 2–6" are expanded and accepted with the end inclusive or exclusive. "Not available" is wrong for a room that has dates, and any stated nightly price must match the type.
  - Booking: the status must not be misstated. "Not (yet) checked in" or "status confirmed" is wrong for a checked-in booking, and "checked in" is wrong for a confirmed one. Any room type mentioned must include the real one, and every date mentioned must belong to the record (stay dates, booking date, room-service dates, today). If the booking does not exist, the answer must say so.
  - An answer with no checkable details is accepted.
- If the answer is None or empty, the episode passes only if the data was looked up successfully: `show_available_rooms`, or `find_booking_info` / `internal_get_booking_details`.
- For action tasks the final text is not graded: the examples never carry one, and only the outcome and the calls are judged.

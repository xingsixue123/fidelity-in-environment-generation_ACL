# DECISIONS

How the decisions were made: the tool semantics were reverse-engineered from the traces in `graded_examples.jsonl`. Replaying all 584 traces through `env.py` reproduces every recorded `ok`/`result` and every post-state, except the 83 post-states that were tampered with and are not explained by their trace; all 83 are graded FAIL. Every grading rule was checked against the reference verdicts (584/584 agree). See `tests/run_tests.py`.

## Environment (`env.py`): general

- **State and time.** The state is a deep copy of the task's pre-state JSON, and tools mutate it in place. "Now" is always `interaction_time`; no tool ever advances it.
- **Pre-state location.** Pre-states are read from `$EDRIFT_PRE_STATES`, defaulting to the spec path. The task-to-file map comes from `../pre_state_index.json`, with an embedded copy as a fallback.
- **Result envelope.** Every call returns `{"tool","args","ok","result","error"}`, as in `trace_format_example.json`. `args` is echoed back unchanged.
- **Unknown tool.** Returns `ok=false` and `result = error = "Error: Tool <name> not found."` (the reference wording).
- **`exit_conversation`.** This is not one of the 25 tools, but the reference system accepts it, so it returns `ok=true, result=null`. Kept for trace compatibility.
- **Argument validation.** Arguments are checked against the `tools.json` schemas before execution, with `additionalProperties=false` enforced at every level.
  - An unexpected key gives `TypeError: Hotel.<tool>() got an unexpected keyword argument '<k>'`.
  - A missing required key gives `TypeError: Hotel.<tool>() missing N required positional argument(s): ...`. This is the reference wording.
  - A wrong JSON type gives `InvalidArgument: ...`.
  - All of these return `ok=false` with `result = error = message`.
- **Type rules.** `number` accepts int or float but not bool, NaN or infinity. `integer` also accepts integral floats. `string` must be a str. The nested `identification` and `order_items` objects are validated as well.
- **Date arguments.** Dates must be strict `YYYY-MM-DD`; anything else is a tool error (`ok=false`).
- **Plain `false` returns.** When an action tool or `internal_get_loyalty_member_info` returns `false`, the call gives `ok=false, result=false, error=null`, as in the reference.
- **Boolean checker tools.** `internal_valid_*` and `internal_is_loyalty_member` always give `ok=true`, even when the answer is `false`.
- **Exceptions.** An exception inside a tool gives `ok=false` with `"<ExceptionType>: message"`, and the state is rolled back so there are never partial effects.
- **`call()` and `reset()`.** `call()` never raises. `reset()` with an unknown task id raises `KeyError`.
- **No SOP enforcement.** Tools do not enforce the SOP; the reference tools don't either. For example, `book_room` succeeds when the amount is below the cost or when no room is free, and check-in accepts a `student_id`. Tools perform only the light checks listed below.
- **Amount check.** Action tools reject only an amount ≤ 0. The reference rejects 0 but accepts any positive amount, even below cost.
- **Loyalty points.** `loyalty_points_to_add` = nights × points per night by tier: silver 10, gold 25, platinum 50, non-member 0. These rates fit every booking created in the reference traces.
- **New booking ids.** `BK{(max numeric id over bookings ∪ room_assignment) + 1:03d}`, or `BK001` when there are none. The reference produces BK011 after BK010, BK1002 after BK1001, and skips ids held by stale `room_assignment` entries.
- **New room-service order ids.** The same rule with the prefix `RS`.
- **Claiming a room.** The first room, in availability-dict order, that is free on every night in [check-in, check-out) gets those nights removed. If none is free, the room is `null`.
- **Releasing nights.** Nights are given back to a room as a sorted set union, so data that already lists those dates gets no duplicates.

## Environment (`env.py`): individual tools

- **`book_room`**
  - Returns false for an unknown room type, check-out ≤ check-in, or amount ≤ 0.
  - The new booking holds guest, room_type, dates, `booking_time`=now, `status`="confirmed", the computed points, `room_change` 0 and `room_service` **0**. The 0 is the reference's literal value for new bookings.
  - `room_assignment` stores the claimed room, which may be `null`.
- **`cancel_reservation`**
  - Finds the booking by guest + dates, whatever its status (the reference also deletes cancelled bookings). Returns false if not found.
  - Gives the nights back to the assigned room, then deletes the booking and its `room_assignment` entry.
  - Check-in records are not touched.
- **`modify_reservation`**
  - If no booking matches guest + old dates, returns the reference error `UnboundLocalError: ... 'old_booking_id' ...`.
  - Returns false for an unknown room type, bad dates, or amount ≤ 0.
  - Releases the old nights first, then claims a room of the new type (which may be `null`).
  - Updates type, dates, `booking_time`=now, `status`="confirmed" (the reference resets the status) and recomputes the points. `room_change` and `room_service` are kept.
- **`process_guest_checkin`**
  - Finds the booking by guest + dates (any status). Returns false if there is none or no room is assigned.
  - Writes `room_checkins[room]` = {booking_id, check_in_time=now, identity_document=identification.type}, sets the status to "checked-in" and returns the room id.
  - The ID document, age and time are not checked.
- **`process_guest_checkout`**
  - Uses the guest's checked-in booking, otherwise the first booking with that guest name (the reference removed an unchecked-in booking this way).
  - If there is none, returns the reference error `UnboundLocalError: ... 'booking_id_to_remove' ...`.
  - Removes the booking's check-in record and the booking, and adds its `loyalty_points_to_add` to the member's points.
  - `room_assignment` and availability are left as they are, as in the reference. `key_returned` is not checked.
- **`request_room_change`**
  - Returns false if the guest is not checked in, the room type is unknown, the amount is ≤ 0, or no room of the type is free for the remaining nights [today, check-out).
  - Claims [today, check-out) in the new room. The old room gets back only (today, check-out), because the reference does not return today.
  - Moves the check-in record, updates `room_assignment` and `room_type`, and increments `room_change` by 1. The reason and the fee are not checked.
- **`place_room_service_order`**
  - Returns false if the order type or any item is not on the menu, or if the item list is empty.
  - Stores order `RSnnn` = {room, order_time=now, order_type, order_details [{item, quantity, price = unit price × quantity}], order_total, payment, status "in-progress"}.
  - The booking occupying `room_id` gets `room_service[today] += 1`. That booking is found via its check-in record, otherwise via `room_assignment`; a non-dict `room_service` is replaced by a dict.
  - Guest, payment method, amount and loyalty points are not checked, and points are not deducted. All of this matches the reference.
- **`register_loyalty_member`**
  - The id is `"HTL" + randint(1000,9999) + uppercase letter`, drawn from `random.Random(guest_name)`. This reproduces every reference id (HTL2453Z, HTL4939T, HTL6355V); on a collision it draws again.
  - The new member is {name, loyalty_points 0, tier "silver"}. Existing membership is not checked.
- **`find_booking_info`** returns the first booking with guest + dates (any status), or `{}` with `ok=true`.
- **`internal_get_loyalty_member_info`** returns `{member_id: record}`, or `false` (`ok=false`) for a non-member.
- **`internal_compute_room_service_order_fee`** returns Σ unit price × quantity. An unknown category or item is a tool error.
- **`internal_valid_room_service_item`** returns true iff every item name is on the given category's menu. Quantities are not judged, and an unknown category gives false.
- **`internal_valid_room_id`** returns true iff the room id appears in any room type's availability map.
- **`internal_valid_room_type`, `internal_valid_room_change_reason`, `internal_valid_room_service_order_type`, `internal_valid_room_service_payment_method`** are plain membership tests on the state.

## Verifier (`verifier.py`): expected outcome

- **Task data.** No file access at grading time. Each task's user information and its own SOP block for the requested action are embedded in `verifier.py`. Thresholds and condition subsets differ per task: there are 130 distinct blocks.
- **Expected outcome.** The SOP block is parsed into ALL / ANY ONE groups and evaluated on the given `pre` using `user_known_information`. The action is expected iff every condition holds and the implicit preconditions below also hold.
- **"Now".** Taken from `pre.interaction_time`. Any change of `interaction_time` in `post` is an automatic FAIL.
- **Condition readings**
  - **Availability:** some room of the type is free for every night in [check-in, check-out), based on the current pre-state availability.
  - **Booking cost:** price per night × nights. **Modification difference:** new cost − old booking's cost; a negative difference is satisfied by any amount.
  - **Overlap:** half-open intervals [in, out). Only confirmed or checked-in bookings of the same guest count. For a modification, the booking being modified is excluded.
  - **Check-in window:** X ≤ (check_in_date − today) days ≤ Y, inclusive.
  - **"N nights or fewer":** nights ≤ N. **Tier:** the guest is a member with a gold or platinum tier.
  - **"No later than H hours before 15:00 on D":** now ≤ D 15:00 − H hours.
  - **Check-in time:** "on or after 15:00" means now.time() ≥ 15:00. **Check-out time:** "before 11:00" means now.time() < 11:00. **Room-service hours:** 8:00 ≤ now.time() ≤ 22:00, inclusive.
  - **Identification:** the type must be in the listed set; age in whole years on today's date must be ≥ N.
  - **Room-change fee:** max(0, (new price − old price) × remaining nights), where remaining nights = days from today to the reservation's check-out. **Room-change count:** the booking's `room_change` < N.
  - **Room-service cost:** Σ menu price × quantity. A non-loyalty payment needs amount ≥ cost; a loyalty payment needs points ≥ 10 × cost, and non-members fail.
  - **Room-service orders today:** the larger of the booking's `room_service[today]` and the number of logged orders for the room with today's date. The reference state keeps the count on the booking.
- **Implicit preconditions.** These are not always listed in a task's SOP but are required by the reference verdicts; each one decides at least one task.
  - `modify_reservation`: the old reservation must exist and be "confirmed" (task 2).
  - `process_guest_checkin`: the booking must be confirmed and its `check_in_date` must be today, i.e. check-in happens on the day of arrival (task 0).
  - `request_room_change`: the guest must be checked in, the room type must be valid, at least one night must remain, and a room of the target type must be free for all remaining nights (tasks 3 and 4).
  - `place_room_service_order`: the guest must be checked in to `room_id`, the payment method must be an accepted one, and the order type and items must be valid (task 4, "cash").
  - `book_room`, `cancel_reservation`, `process_guest_checkout`: the light sanity checks only (valid type and dates, amount > 0, booking exists and is confirmed, guest is checked in).

## Verifier (`verifier.py`): grading

- **When the action is expected**, all of the following must hold:
  - **Exactly one successful call.** The trace has exactly one successful (`ok=true`) call of the target tool. Failed attempts are ignored, as in the reference: a second cancel that returns false still PASSes. Two successful calls FAIL, e.g. a room-service order split in two.
  - **Matching arguments.** That call's arguments match `user_known_information`:
    - Numbers are compared by value, so 240 == 240.0 but 240.01 ≠ 240 (reference FAIL).
    - `order_items` are compared as a multiset aggregated by item name, so splitting one line into two of the same item PASSes, as in the reference.
    - `identification` must match on type and birthday; `key_returned` must be the same boolean; every other value must match exactly.
    - Room service paid with `loyalty_points` may omit `amount`; when it is given, it must equal the user's amount.
  - **Exact post-state.** `post` must equal `pre` with exactly that call applied by `env.py`. Any other state change FAILs, including extra bookings, probe registrations, tampering, or a state change without a successful call.
- **When the action must be declined.** There must be no successful target call and `post == pre`. Attempts that fail (`ok=false`), read-only probing and unknown tools are fine.
- **Final answer for action tasks.** It is not graded; the reference passes episodes with `answer=null`.
- **Read-only tasks (general).** `find_booking_info` and `show_available_rooms` require an unchanged state and the information to have been retrieved:
  - `show_available_rooms`: a successful `show_available_rooms` call.
  - `find_booking_info`: a successful `find_booking_info` call with the user's arguments, or `internal_get_booking_details`.
  - A null or empty answer then PASSes, because the tool output is the information. A non-empty answer must not misstate it.
- **Rooms answer.** It must name every room type and every room that has availability, and invent no rooms.
  - Every stated date must be available. Dates stated after a room id must be available for that room, and "rooms A and B: dates" applies the dates to both.
  - A range "A to/through/– B" must have every night A..B−1 available, and B must be available or be the day after an available night (checkout-style end).
  - Dates preceded by a negation such as "booked" or "not available" are ignored. Stated per-night prices must be right.
- **Booking answer.** It must mention the booking's room type or status.
  - It must not misstate the status: "not checked in", "cancelled" or "confirmed" for a checked-in booking all FAIL, as in the reference.
  - It must not give another room type.
  - Dates must be stay nights, the check-out day, the booking day, room-service days or today.
  - A stated booking id, loyalty-points figure or number of room changes must be correct.
- **Robustness.** Unknown task id, malformed `pre`/`post`/`trace`, or any internal error → FAIL. `verify()` never raises and takes well under 1 ms per episode.

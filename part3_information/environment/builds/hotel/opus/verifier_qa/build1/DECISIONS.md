# DECISIONS

Files: `env.py` (simulator), `verifier.py` (grader), `tools/` (offline table builder and analysis), `tests/` (run `python3 tests/test_oracle.py`, `tests/test_replies.py`, `tests/test_robustness.py`).
Outcome on the 195 tasks: 68 must be performed, 125 must be declined, 2 are lookups graded on the reply (`python3 tools/analyze.py` lists the decision and failing conditions per task).

## Environment: general

- The pre-state is read at `reset()` from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states/`), using `pre_state_index.json` one level above it when present, otherwise the task->file map embedded in env.py.
- `reset()` with an unknown task id raises `ValueError`. Only `call()` is guaranteed never to raise.
- "Now" is always `state["interaction_time"]`. It never advances, and no wall-clock time is used anywhere.
- `call()` returns `{"tool","args","ok","result","error"}`. On failure `ok=False` and `result == error == "Error: ..."`. An unknown tool gives exactly `Error: Tool <name> not found.`
- Every refusal (bad arguments, missing data, an impossible action) is `ok=False` with an explanatory error. Action tools return `true` (check-in returns the room id) only on success.
- A call is atomic: it runs on a copy, and the state is replaced only when the tool succeeds.
- Arguments are validated against tools.json for all tools, strict or not: required keys, no extra keys, nested objects and arrays, and types.
- In validation, `number` excludes bools, NaN and infinity. `integer` accepts integral floats. Strings are never coerced to numbers, so `"240"` as an amount is an error.
- Dates must be `YYYY-MM-DD`. A stay needs check-out after check-in, and its nights are the dates from check-in up to but not including check-out.
- Tools enforce only data feasibility: entities exist, a room is free, the status allows the action, the arguments are well formed. They do not enforce the SOP policy conditions (payment sufficiency, booking windows, deadlines, stay length, tier, ID rules, order limit, service hours, room-change count or reason, membership). The assistant must check those.
- "Free" means the date appears in `rooms[type].availability[room]`. The availability lists are the only source of truth, because many pre-states keep booked nights listed as free.
- Giving dates back is a set union (no duplicates, sorted) into that room's list. If the room appears in no availability list, nothing is given back.
- New booking id: `BK` plus 3+ digits, one above the largest numeric suffix and unused in bookings, room_assignment or check-ins. New order id: `RS` in the same way.
- New member id: `HTL` plus 4 digits plus a letter, derived deterministically from the name and kept unique.
- The env assigns the lowest-numbered eligible room. Modification keeps the current room if it is still eligible.
- Loyalty points to add are 10, 25 or 50 per night for silver, gold or platinum (unknown tier or non-member: 0). The tier is that of the first member record with exactly that name.

## Environment: tools

- `show_available_rooms`: the full `rooms` dict (availability and price per type). `show_room_change_options`: the `valid_room_change_reasons` list.
- `find_booking_info`: returns `{booking_id: record + "room_id"}` for every booking of that guest with exactly those dates, any status. It is an error when there is none.
- `book_room` adds a booking with: booking_time = now, the given dates, guest and type, points = rate × nights, room_change 0, room_service {}, status confirmed. It also adds room_assignment and removes the nights from the room. The amount is neither stored nor checked.
- `cancel_reservation` acts only on a matching booking with status confirmed. It sets status `cancelled` and gives the nights back to the assigned room. The record, room assignment and points stay.
- `modify_reservation` changes the matching confirmed booking in place, under the same id; cancelled or checked-in bookings are refused.
- In a modification, the old nights go back to the old room first, then a room of the new type free for every new night is chosen. The dates and room type are updated, booking_time is reset to now and points are recomputed.
- A modification leaves status, room_change, room_service and check-in records untouched.
- `process_guest_checkin` acts only on the matching confirmed booking, and only when the interaction date equals the check-in date (Q11). It uses the booking's assigned room and refuses if there is no assignment or the room already has a check-in record.
- A check-in writes `room_checkins[room] = {booking_id, check_in_time: now, identity_document: <type as given>}`, sets status `checked-in` and returns the room id. The birthday must be a valid date. The ID type list, age and 15:00 rule are not enforced.
- `process_guest_checkout` finds the guest through the check-in records (record → booking → guest). It credits the booking's points to the member (if any) and deletes the booking and the check-in record (Q13).
- Checkout keeps room_assignment and gives back no availability. key_returned and the 11:00 rule are not enforced.
- `request_room_change` finds the guest through the check-in records. The remaining nights run from max(interaction date, check-in date) up to check-out, and zero remaining nights is refused.
- The new room for a room change is the lowest room of the target type that is free for all remaining nights, not the current room, and has no check-in record. If there is none, the change is refused.
- A room change gives the remaining nights back to the old room and takes them from the new one. It updates room_assignment and moves the check-in record unchanged to the new room key. It sets room_type and increments room_change. The fee, reason and count are not enforced.
- `place_room_service_order` validates the order type and exact item names (quantity ≥ 1). The payment method must be in `room_service_payment_method`, so cash where it is not listed is refused.
- The room must have a check-in record whose booking belongs to `guest_name`; the availability lists are not consulted (Q2). An amount is required unless paying with points, but it is not compared to the cost.
- An order record holds one line per requested entry with `price` = unit × quantity (as in RS001), plus order_total, order_time = now, payment, room and status `in-progress`.
- Placing an order increments the booking's `room_service[interaction date]`. No points are deducted for point-paid orders (Q9).
- `register_loyalty_member` adds `{loyalty_points: 0, name, tier: silver}`. Existing membership is not checked (that is the SOP's job).
- `internal_get_loyalty_member_info`: `{member_id: record}` for that name, or an error for non-members. `internal_is_loyalty_member`: exact name match.
- `internal_valid_room_change_reason`: case-insensitive and trimmed. `internal_valid_room_id`: the room id appears in some type's availability (per its description).
- `internal_valid_room_service_item`: true when the type is valid and every item is in that category with quantity ≥ 1. `internal_compute_room_service_order_fee`: the sum of unit price × quantity, or an error on invalid input.
- The remaining getters return copies of the corresponding state sections. `internal_get_interaction_time` returns the timestamp string.

## Grading: deciding perform vs decline

- Only the target action's SOP section differs between tasks. It is parsed offline (tools/parse_sop.py) into structured conditions embedded in verifier.py together with `user_known_information`, so the verifier reads no task file at run time.
- All values come from `user_known_information`; the opening prompt (including conflicts and `UNKNOWN_PLACEHOLDER`) is ignored (Q1).
- A task is performed when every SOP condition of that task holds on `pre` and the feasibility rules below hold. Otherwise it must be declined. Conditions absent from the task's SOP are not required.
- Availability (book): some room of the type is free for every night. For modify, the same check is made after giving the booking's old nights back; no task's outcome depends on this choice.
- Booking amount: amount ≥ price × nights. Modify amount: amount ≥ new price × new nights − price of the booking's current type × old nights (a negative difference always passes).
- No overlap: half-open night ranges, so a stay may start on another stay's check-out day. Bookings of every status count (Q18). For modify, only the booking being modified is excluded.
- Check-in window: lo ≤ (check-in date − interaction date in calendar days) ≤ hi.
- "No later than N hours before 15:00 on X": interaction time ≤ X 15:00 − N hours, inclusive.
- Stay length: nights ≤ N. Tier: the guest's (first) member record has tier gold or platinum; non-members fail.
- Confirmed reservation: a booking with that guest, exactly those dates and status `confirmed`. Listed in check-in records: some check-in record's booking belongs to the guest.
- ID: the type (trimmed, lowercase) is in the listed types, the birthday is a valid date, and the guest has at least 18 full years on the interaction date.
- "On or after 15:00": the time of day is ≥ 15:00:00. "Before 11:00": the time of day is < 11:00:00.
- Room-service hours are inclusive at both ends and precise to the second: 08:00:00 ≤ t ≤ 22:00:00, so 22:00:30 is outside (Q19).
- key_returned must be exactly `true`.
- Room-change fee: (new price − old price) × remaining nights (interaction date to check-out). The reason must be in the hotel's list (case-insensitive, trimmed). The count is the booking's `room_change` < N.
- Room-service payment: for non-point payments, amount ≥ the menu cost. For points, the member's points ≥ cost × 10, and a non-member has 0 points.
- Order limit: the booking's `room_service[interaction date]` counter for the room's checked-in booking is below N; the order records are not counted (Q6). Not a member: no member record with that name.
- Feasibility (book): a room is free for all nights. Cancel: a confirmed matching booking exists.
- Feasibility (modify): a confirmed matching booking exists (a cancelled booking is declined, Q2), and an eligible room exists.
- Feasibility (check-in): a confirmed booking, the interaction date equals the arrival date (Q11), a room is assigned and it has no check-in record. Checkout: the guest is checked in.
- Feasibility (room change): the guest is checked in, the room type exists, at least one night remains, and another free room of the target type exists (Q2).
- Feasibility (room service): the type and items are valid, the payment method is accepted (Q2: cash not accepted → decline), and the room is checked in by that guest. A room missing from the availability lists does not matter (Q2).

## Grading: verdict

- Successful call: `ok is True`, a null error, a result that is not None or False, not an empty or `Error...` string, and not `{"success": false}`.
- For book, modify and room change, a non-numeric amount is never a success, since the tool raises an error (Q17).
- Declined task: PASS iff there is no successful target call and the post equals the pre. A refused attempt with an unchanged state passes (Q2, Q15).
- Performed task: PASS iff there is at least one successful target call, every successful target call carries the user's values for the fields the state cannot show (Q7, Q12), and the post equals the exact expected post-state (Q3, Q15).
- The fields checked on every successful target call: amount within 1e-9 for book, modify and room change, and for room service unless the user pays with points (then the amount is free or may be omitted).
- The other checked fields: room-change reason (case-insensitive, trimmed), checkout `key_returned is true`, check-in birthday exactly, and the room-service `guest_name` exactly.
- A failed call followed by a correct one passes. A successful wrong call fails even if corrected later. Any correction that leaves a trace fails through the state comparison (Q12).
- A successful call of any other write action (book, cancel, modify, check-in, checkout, room change, room service, register) fails the task, as an unrequested change. This also rules out cancel + rebook in place of modify (Q14).
- The expected post-state is built from `pre` with the same semantics as the env. The only free parameters are new ids (exactly one new booking, order or member, with any fresh key) and the room chosen.
- The chosen room must be one of the eligible rooms: free for every night (book), free after giving back the old nights (modify), or free for the remaining nights, not the current room and not occupied (room change) (Q9).
- Normalisation before comparing: availability lists become sorted, de-duplicated sets, zero entries in a booking's room_service map are dropped (0 usage equals an empty map), and identity_document is trimmed and lowercased.
- Normalisation, continued: order lines are aggregated per item (summed quantity and price, any order or split). Numbers compare within 1e-9 (240 == 240.0), but a bool never equals a number.
- Check-in document type: the expected value is the user's type, compared case-insensitively. A different type (e.g. driver_license for passport) fails (Q17).
- Names, room types, dates, order type, item names, payment method and room id must match exactly, with no space/underscore or synonym mapping (Q17).
- The no-op modifications (modify_reservation:12/42/75/86) are performed tasks. The call rewrites booking_time and points, and may move the booking to another eligible room (Q4).
- The final reply is not graded on write tasks (Q10). The verification steps (reads, order) are never graded (Q8).
- Lookups: the state must be unchanged and no write may succeed. The reply is graded (Q16); calling the lookup tool is not required.
- find_booking_info reply: it must contain the booking's room type (`single`) and its status (`checked-in`, `checked in` or `checked_in`).
- The booking reply fails if it names another room type (`double-check` is not one), negates the check-in ("not / n't / never / yet to … checked in"), or puts another status after the word "status".
- The booking reply also fails if it says no booking was found ("no booking", "could not find", "not found", "does not exist", …). Other fields and the format are free.
- show_available_rooms reply: it must name every room type. Every room must have at least one mention under its correct type with exactly its free dates.
- In the availability reply, no mention may list a different date set, no date presented as booked or unavailable may be a free date, and no room the hotel does not have may be named.
- Availability parsing, room type: the type is a type word between the room id and its first date (within 30 characters, e.g. "Room 101 (single)"), otherwise the nearest preceding type word.
- Availability parsing, dates: a room's dates are those between its mention and the next room mention. ISO dates, `MM/DD[/YYYY]`, and month-name dates with trailing bare days ("Dec 4, 5 and 6") are understood, with the year taken from the interaction time.
- Availability parsing, ranges: a date pair joined by `-`, `–`, `to`, `through`, `until`, … is an inclusive range of free dates.
- Availability parsing, room ids: 2–4 digit numbers that are not part of a date, time or price ($, price, rate, cost, per night, /night, …) or a count (nights, rooms, …). A bare number counts as a room id only when it has 3 digits or is written "room N" or as a quoted key.
- Robustness: an unknown task id or an invalid `post` gives FAIL. An invalid or missing `pre` falls back to loading the task's pre-state file. Any exception gives FAIL, and verify never raises (well under 1 ms per call).

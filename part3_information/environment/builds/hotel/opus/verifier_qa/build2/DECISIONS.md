# DECISIONS

One line per interpretation choice. "Owner Qn" = binding answer n from the environment owner.

## General / plumbing
- "Now" is always the state's `interaction_time`; it never advances during an episode, and no wall-clock time is used.
- `Env.reset` reads `$EDRIFT_PRE_STATES/<file>` (default: the spec's `pre_states`). The file name comes from `pre_state_index.json` one level above that directory when it lists the task, otherwise from the copy of the map embedded in env.py. An unknown task id raises `ValueError` (that is a harness bug, not an agent call).
- `Env.state()` returns a deep copy of the full state, with the same layout as the pre-state files (`{}` before any reset).
- Call envelope: `{"tool","args","ok","result","error"}`. An error has `ok=false` with `result` = `error` = message, as in trace_format_example.json. A business refusal is `ok=true, result=false`.
- Unknown tool: `Error: Tool <name> not found.` (exact text from the trace example).
- Schema validation follows tools.json: all required keys present, no extra keys (also for the two `strict:false` tools, whose schemas still say `additionalProperties:false`), correct JSON types; `bool` is neither number nor integer; NaN/inf are rejected.
- An explicit `null` for an optional argument (only `place_room_service_order.amount`) is treated as omitted.
- Date arguments (`check_in_date`, `check_out_date`, `old_*`, `identification.birthday`) must be valid `YYYY-MM-DD` dates, otherwise the call is an error.
- Read tools return an error for missing data (no matching booking, a guest who is not a member, an unknown order type or menu item). Action tools return `false` when they cannot act.
- Action tools enforce data integrity only: the record exists and has the right status, a concrete free room exists, the menu/type/payment method exist, check-in happens on the arrival day, and no duplicate member is created. They do not enforce the per-task SOP policy (amounts, time windows, hour cutoffs, night limits, tiers, overlap, counters, reasons, key returned, ID type, age). Checking policy is the assistant's job, and the grader judges it.
- A write that raises midway is rolled back, so no partial write ever reaches the state.
- Generated IDs are deterministic. Bookings get `BK%03d` with the next free number (avoiding existing booking and room-assignment keys), orders get `RS%03d`, and members get `HTL####X` (derived from crc32 of the name, collision-free).
- Free-date lists: giving dates back is a set union (re-sorted, no duplicates); taking dates removes them; a room that is not listed in any availability section is never created.

## Tool semantics
- `show_available_rooms`: returns the whole `rooms` dict (types -> availability + price_per_night), as in the trace example.
- `show_room_change_options`: returns `valid_room_change_reasons`.
- `find_booking_info`: needs an exact guest + check-in + check-out match (any status); returns `{"booking_id": id, **record}`; no match is an error.
- `book_room`: needs a valid room type, at least 1 night, and a room of that type free for every night. It assigns the lowest-numbered such room and creates the booking with `booking_time`=now, `loyalty_points_to_add` = 10/25/50 per night (silver/gold/platinum, 0 for non-members), `room_change` 0, `room_service` {} and status `confirmed`. It records the assignment and removes the nights from that room's free list.
- `cancel_reservation`: needs the guest's booking with exactly these dates and status `confirmed`; sets status `cancelled` (the record is kept) and gives the nights back to the assigned room; the room assignment entry is kept.
- `modify_reservation`: needs the guest's `confirmed` booking with the old dates (a cancelled booking cannot be modified), a valid new type, at least 1 night, and a room of the new type free for all new nights. The booking's own old nights count as free for this check, and the current room is kept when it is eligible. The tool gives the old nights back, takes the new ones, and changes dates and type in place (same booking id), with `booking_time`=now and recomputed loyalty points; status, `room_change` and `room_service` are unchanged.
- `process_guest_checkin`: needs a `confirmed` booking for guest + dates whose check-in date equals the interaction date (Owner Q11), with an assigned room not occupied by another booking. It sets status `checked-in`, writes `room_checkins[room] = {booking_id, check_in_time: now, identity_document: <type as given>}` and returns the room id.
- `process_guest_checkout`: needs a check-in record of the guest. It credits the booking's `loyalty_points_to_add` to the member (tier unchanged), deletes the check-in record and the booking, keeps the room assignment and gives no dates back (Owner Q13).
- `request_room_change`: needs the guest's check-in record, a valid target type, at least 1 remaining night, and another room of the target type free for all of them. Remaining nights run from max(interaction date, check-in date) up to (not including) check-out. The tool gives those nights back to the old room and takes them from the new one, sets `room_type`, adds 1 to `room_change`, updates the assignment and moves the check-in record unchanged to the new room key; `booking_time` and loyalty points are unchanged.
- `place_room_service_order`: needs `room_id` to hold a check-in record whose booking belongs to `guest_name` (availability lists are irrelevant, Owner Q2), a valid order type, a non-empty item list from that menu with quantity >= 1, and a payment method in `room_service_payment_method`. It creates an order with lines aggregated per item (`price` = unit price x quantity, as in RS001), `order_total` = menu sum, `order_time`=now, `payment`, `room` and status `in-progress`, and adds 1 to the booking's `room_service[interaction date]`. Points are never deducted (Owner Q9).
- `register_loyalty_member`: refuses a name that is already a member; otherwise adds `{loyalty_points: 0, name, tier: "silver"}`.
- `internal_get_loyalty_member_info` returns `{member_id: record}`; `internal_compute_room_service_order_fee` returns the menu sum; `internal_valid_room_service_item` checks that every item is on the given category's menu.
- `internal_valid_room_change_reason` compares case-insensitively after trimming. `internal_valid_room_type`, `_order_type` and `_payment_method` compare exactly. `internal_valid_room_id` = the id is listed in some type's availability.

## Deciding performed vs not performed (from `pre` and the user's known information only, Owner Q1)
- Each task's own SOP section for its action is parsed at build time (tools/build_tasks.py) into rules, with that task's thresholds, and embedded in verifier.py; verifier.py reads no files.
- A task is performed iff every SOP rule holds AND the action is physically possible (see the tool preconditions above, plus: room service needs an accepted payment method; a room change needs a free room of the target type and at least 1 remaining night; modify needs a non-cancelled booking; check-in needs the arrival day). Owner Q2/Q11.
- Availability rule: book = some room of the type free for every night in pre; modify = the same, but the booking's own old nights count as free; an unknown room type fails.
- Amount rules: book needs amount >= price x nights; modify needs amount >= new cost - old cost (old cost from the booking's current type and dates, so a negative difference is always covered); room change needs amount >= (new price - old price) x remaining nights. All are compared with a 1e-9 tolerance.
- Overlap: any other booking of the same guest name, of any status (cancelled included), whose half-open night range intersects the new one; modify excludes the booking being modified (Owner Q18).
- Check-in date window "no earlier than X and no later than Y days after": X <= (check_in_date - interaction date) <= Y, inclusive at both ends.
- "No later than H hours before 15:00 on D": interaction time <= D 15:00 - H hours (inclusive). D is `check_in_date` or `old_check_in_date`, whichever the task's SOP names.
- "Span exactly N nights or fewer" means nights <= N. The tier rule means the guest's member tier is gold or platinum (non-members fail). ANY-groups are ORs.
- Check-in ID rule: the trimmed, lower-cased type must be in the listed types, and the age on the interaction date must be >= 18 (an invalid birthday fails). "On or after 15:00" is inclusive.
- Checkout: "before 11:00" is strict (11:00:00 is too late); "listed in the room check-in records" = some check-in record's booking has this guest name.
- Room change: the reason is valid iff its trimmed, lower-cased form is in the hotel's list (so `early_checkout` and `personal_preference` are declined, Owner Q5); the room-change count is the booking's `room_change` counter.
- Room service: payment rule = for non-points payment, amount >= menu cost; for points, the member's points >= 10 x cost (non-members fail). The order limit is the booking's `room_service` counter for the interaction date (Owner Q6). The time window is inclusive, `08:00:00 <= now <= 22:00:00`, so 22:00:30 is outside (my call on the point the owner left open, Owner Q19).
- Registration: performed iff no member has exactly this name.

## Grading write tasks
- Successful call = `ok is true`, no error, and a result that is not false, not null, not empty and not an "Error..." string (check-in returns a room id).
- Any successful call of a write tool other than the task's action FAILs, in every task (this covers cancel+rebook even if the same id comes back, Owner Q14, and side effects).
- Not performed: PASS iff there is no successful target call and the normalised post equals the normalised pre (a refused or erroring attempt is fine).
- Performed: at least 1 successful target call; every successful target call must carry the user's values for the arguments the state cannot show; the normalised post must equal one acceptable expected state (Owner Q3/Q12/Q15).
- Args checked per successful call:
  - book/modify: amount == known amount (numeric, 1e-9, bool rejected).
  - room change: amount == known amount, and the reason equals the user's reason (case-insensitive, trimmed).
  - room service: `guest_name` exact, and the amount equals the known amount unless payment is `loyalty_points` (then the amount is free or may be omitted).
  - checkout: `key_returned is True`.
  - check-in: birthday exact, and the type equals the user's type case-insensitively.
- Expected state = pre plus exactly the writes described under Tool semantics, using the user's known values and the pre-state's interaction time.
- Freedom 1: new ids. Post must contain exactly one key not present in pre in `bookings` / `room_service_orders` / `loyalty_members`, and the expected record (and its room assignment) is placed under that key; any id format is accepted.
- Freedom 2: which room. Any room of the requested type free for all nights (modify: counting its own old nights; room change: excluding the current room) is accepted, and the availability changes must match the room actually chosen.
- Cancel: the spec does not say whether the room-assignment entry of a cancelled booking is kept, so both kept and removed are accepted; status `cancelled` and the dates given back are required.
- Normalisation (applied to both sides):
  - free-date lists become sorted sets;
  - `room_service` entries with value 0 are dropped;
  - `order_details` become item -> (total quantity, total price), when the lines are well-formed;
  - `identity_document` is trimmed and lower-cased;
  - numbers compare within 1e-9, and booleans never equal numbers.
- Everything else must be identical, including unrelated parts of the state (no other change allowed).
- The final reply is ignored on write tasks (Owner Q10).

## Grading the two lookup tasks (Owner Q16)
- State must be unchanged and no write may succeed.
- The data must actually have been read: a successful `find_booking_info` or `internal_get_booking_details` for the booking lookup, and a successful `show_available_rooms` for availability.
- The reply must be a non-empty string of at most 200 000 characters (longer is not a reasonable answer and would threaten the time budget).
- Booking reply, required: the booking's room type as a word (`single`/`singles`); the status written as `checked in` / `checked-in` / `checked_in` / `checked into`.
- Booking reply, FAIL conditions:
  - it names another hotel room type (`double`/`suite`; "double-check" is not a room type);
  - it negates the check-in (not/never/n't/yet to ... checked in);
  - "status" is directly followed by a different status word (confirmed, cancelled, pending, checked-out, reserved, booked, no-show, completed);
  - it says the booking was not found (no booking/reservation found, could not find, not found, does not exist).
- Availability reply: every room type must be named, and every hotel room must be mentioned. For each room, every mention that has dates attached must sit under the correct type and give exactly the room's free dates.
- How rooms and dates are attached:
  - a room's type is a type word between the room id and its first date, otherwise the nearest preceding type word (heading);
  - a room's dates are the dates after its id, up to the next room id or the next type word that follows a date;
  - mentions without dates are ignored.
- Date formats understood: ISO dates; "Dec 4"/"December 4th"/"4 December" with optional year; M/D[/Y]; lists ("Dec 4, 5 and 6"); and inclusive ranges with to/through/until/-/–/→ ("Dec 2–6", "2024-12-02 to 2024-12-06"). The year defaults to the interaction year.
- Dates inside a clause about booked/occupied/unavailable/reserved/except are not counted as free (e.g. "(booked Dec 3–5)").
- Room-id detection skips prices ($110, 110/night, price_per_night: 110, "110 per night"). A room the hotel does not have is detected only when written as "room(s) N", in a list after it, or as a quoted key `"N":`. Bare unknown numbers are not treated as rooms.

## Task-specific consequences (derived, listed for transparency)
- modify_reservation:12/42/75/86: performed; a successful modify call is required (Owner Q4).
- place_room_service_order:9/14 (room 101 missing from availability): performed.
- place_room_service_order:4 (cash): declined.
- place_room_service_order:10/15 (counter = 3): declined.
- request_room_change:3 (0 nights left), :4 (no free single), :7/:11 (invalid reason): declined.
- process_guest_checkin:0 (not arrival day): declined.
- modify_reservation:2 (cancelled booking): declined.
- Totals: 68 write tasks performed, 125 declined, plus the 2 lookups.

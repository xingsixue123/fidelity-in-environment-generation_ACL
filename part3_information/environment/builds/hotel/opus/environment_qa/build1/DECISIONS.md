# Interpretation decisions

One line per decision. "Owner" = fixed by the environment owner's answers (followed as given); everything else is my own call.

## Simulator (env.py): general

- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states`). The task -> file map is built into env.py; `../pre_state_index.json` overrides it when that file is present.
- `reset()` with an unknown task id raises `KeyError`, because that is a harness error. `call()` never raises.
- Owner: there is no schema validation. Arguments are passed as Python keyword arguments, so a missing or unknown argument gives `TypeError: <fn>() ...`. Values are used as passed: no type checks and no coercion.
- If `args` is `None`, it is treated as `{}`. If `args` is not a dict, the result is the error `TypeError: <tool>() argument after ** must be a mapping, ...`.
- Owner: result kinds. A call to an unknown tool gives `ok=false`, and both `result` and `error` are `"Error: Tool <name> not found."`. An exception gives `ok=false`, and both `result` and `error` are `"<ExcClass>: <message>"`. A refusal (the tool returns a bare False) gives `ok=false`, `result=false`, `error="False"`. Every other call gives `ok=true` with the value, even when that value is false or `{}`.
- Exceptions are real Python exceptions raised by code built like the owner's description: `UnboundLocalError` for a missing booking in modify/checkout, `TypeError: 'NoneType' object is not subscriptable` for a room change by a guest who is not checked in, and `KeyError: '101'` for a missing check-in record.
- `exit_conversation` (named by the owner, though not in tools.json) takes no arguments, writes nothing and returns `true`. Any other name is an unknown tool.
- Tool results are deep copies made JSON-safe. A `None` there stays JSON `null`, e.g. when `process_guest_checkin` is used on a booking with no assigned room.
- Owner: `state()` writes `None` as `"<None>"`. I also write a `None` dict key (a check-in record stored under no room) as `"<None>"`. On load, a `"<None>"` value in room_assignment becomes `None` again.
- Owner: "now" is the state's `interaction_time`. No tool changes it, and no tool enforces an SOP condition (time, amount vs. cost, limits, reasons, ID type, ...).
- Every string comparison is exact and case-sensitive. Stored strings are kept verbatim.
- Order of checks inside a tool, where the owner did not fix it: amount, then room type, then date parsing and date order, then the booking lookup (book_room, modify_reservation, request_room_change). cancel_reservation parses dates first, then checks the booking. process_guest_checkin looks up the booking before reading `identification`.
- Dates are parsed with `datetime.strptime(s, "%Y-%m-%d")`. That also accepts non-padded forms such as `2024-12-4`, which are then stored as passed.
- Night lists are generated as zero-padded `YYYY-MM-DD` strings over the half-open range `[check_in, check_out)`.

## Simulator (env.py): ids and records

- Owner: a new booking id is `"BK" + str(max numeric suffix over bookings and room_assignment keys + 1).zfill(3)`. The numeric suffix is the trailing digit run of the key; keys without one are ignored. With no booking and no assignment at all, the first id is `BK001`.
- Owner: a new order id is `"RS" + str(max numeric suffix of order ids + 1).zfill(3)`. The first one is `RS001` when there are no orders.
- Owner: a member id comes from `random.Random(guest_name)`: `"HTL" + str(randint(1000, 9999)) + choice(ascii_uppercase)`. "Jane Smith" gives HTL6355V. A local `Random` instance is used, so the global random state is never touched.
- `register_loyalty_member` with a `guest_name` that is not str/int/float/bytes raises `TypeError` instead of seeding from the OS. That case includes `None`, which would make the id nondeterministic.
- Owner: a new booking has exactly 9 fields, `status="confirmed"`, `booking_time=interaction_time`, `room_change=0`, `room_service=0` (the int), and `loyalty_points_to_add` = rate x nights. The rate is 10 for silver, 25 for gold, 50 for platinum and 0 for a non-member, taken from the first member with that exact name, with the tier lower-cased. An unknown tier string gives 0.
- Owner: a new order is `{room, order_time, order_type, order_details[{item, quantity, price=unit*qty}], order_total, payment, status:"in-progress"}`. Lines keep the given order and are not merged. A missing quantity is stored and charged as 0.
- Owner: a new member is `{"name", "loyalty_points": 0, "tier": "silver"}`, with no duplicate check. If the generated id already exists, that record is overwritten.

## Simulator (env.py): per tool

- Owner: book_room assigns the first room of the type (in dict order) whose list holds every night and removes those nights. If no room fits, the booking is still written with assignment `None` and the call returns True. It refuses only on amount <= 0, an unknown type, or check_in >= check_out.
- Removing nights from a list drops every occurrence of each date. The pre-states contain no duplicates, so this changes nothing in practice.
- Owner: giving nights back adds only dates that are missing, then sorts the list (string order, so a malformed `"2024-08"` sorts first). A missing room key is created.
- modify_reservation also creates the room key under the old type when the old room has none there. The owner left this case to me.
- Owner: modify_reservation changes the same booking in place. It gives the old nights back, then re-picks the first room that fits, after the give-back. It sets the dates and type, `booking_time`, `status="confirmed"` and the recomputed points, and keeps `room_change` and `room_service`. It never touches room_checkins. It returns True even with no room (assignment `None`).
- Owner: cancel_reservation deletes the first booking with that guest and dates, whatever its status, and its assignment, and gives the nights back to the assigned room under the booking's type. A check-in record of that booking stays.
- Owner: process_guest_checkin writes `room_checkins[assigned room] = {booking_id, check_in_time, identity_document: identification.get("type", "")}`, sets the booking to "checked-in" and returns the room. It overwrites any existing record at that room. The birthday is ignored.
- Owner: process_guest_checkout deletes the guest's first booking (any status) and the first check-in record pointing to it. It credits that booking's `loyalty_points_to_add` to the first member with the name, keeps the assignment, gives no nights back and ignores `key_returned`. The new balance is computed before anything is written.
- Owner: request_room_change picks the guest's first booking with status "checked-in". The old room gets back `[today+1, check_out)`, and the new room must hold `[today, check_out)`. The search runs on a scratch copy, so a refusal writes nothing. The type is set, `room_change` goes up by 1, the assignment is set, and the check-in record moves to the new room key unchanged. A missing record raises `KeyError` after those writes (a partial write, as the owner specified).
- Owner: place_room_service_order checks only the order type and the menu item names. It writes the order, then adds 1 to `room_service[today]` of the booking in the first room_assignment entry for that room, if that booking still exists. An int `room_service` gives a TypeError after the order is written. guest_name, amount and payment_method are never checked.
- Line prices and totals use plain Python arithmetic. A non-numeric quantity therefore raises TypeError before anything is written.
- Owner: the read tools return their state section verbatim. `internal_get_loyalty_member_info` returns `{member_id: record}`, or refuses (bare False) for a non-member.
- Owner: `internal_valid_room_service_item` and `internal_compute_room_service_order_fee` refuse an unknown order type. The fee tool also refuses an unknown item. The item validator returns true/false (ok=true) when the type is valid.

## Verifier: which tasks must be performed

- The verifier contains a table, built offline from tasks.json and the pre-states, with each task's action, `user_known_information` and whether the action must be performed. Grading never reads files.
- Owner: only `user_known_information` counts. The opening prompt, including conflicting values and UNKNOWN_PLACEHOLDER text, is ignored.
- A task is performed exactly when every SOP condition in its own `assistant_instructions` holds in the pre-state for the user's values, and none of the owner's extra "do not perform" rules below applies.
- Availability means some single room of the type whose free-date list holds every night of `[ci, co)`. Rooms are never combined, and room_assignment is not consulted (owner answer 58).
- For a modification, availability is checked after giving the booking's old nights back to its assigned room. This is what makes the owner's no-change modifications (12/42/75/86) feasible.
- The booking cost is price_per_night x nights. The modification difference is the new cost minus the old cost. The amount must be >= the cost or the difference; a negative difference is always covered.
- Room-change fee = (new price - old price) x the nights in `[interaction date, check_out)`. A negative fee is always covered.
- Owner: the overlap rule counts bookings of every status and compares half-open night ranges. A modification excludes only the booking being modified.
- The booking window counts whole days from the interaction date to `check_in_date`, inclusive at both bounds.
- A deadline is `interaction_time <= (date at 15:00) - N hours` ("no later than", inclusive).
- The night limit: nights <= N, or the guest (first member with that exact name) has tier gold or platinum.
- Check-in time: `now >= 15:00:00` on the interaction date. Checkout time: `now < 11:00:00`.
- The room-service window is inclusive: 08:00:00 <= now <= 22:00:00 (owner). I count 22:00:30 as outside: only exactly 22:00:00 is inside.
- The age rule: the guest has reached 18 by the interaction date (calendar years). The ID type is compared case-insensitively against the listed types.
- "Listed in the room check-in records" means some room_checkins record points to a booking of this guest. For room service, that record must also be for the ordered room.
- Owner (6): the room-service order limit counts the guest's booking's `room_service[interaction date]` counter, not the order records. So place_room_service_order:10/:15 are declined.
- Loyalty-point payment needs a member with points >= cost x 10. A non-member fails.
- Owner (2): not performed: paying with a method that is not in `room_service_payment_method` (:4 cash), a room change with no free room of the target type (:4), a room change with zero nights left (:3), and modifying a cancelled booking (modify:2).
- Owner (2): a room missing from every availability list does not block room service (:9, :14 are performed).
- Owner (5): a room-change reason that is not in `valid_room_change_reasons` means the change is not performed, even when the task's SOP omits the reason rule (:7, :11). An unknown target type (penthouse) or a guest who is not checked in also means not performed.
- Owner (11): check-in is performed only on the arrival day (`check_in_date == interaction date`). That declines process_guest_checkin:0 and :1.
- A modification needs the guest to have a booking with exactly the old dates. A checkout needs the guest's first booking to be the checked-in one. Both hold whenever the SOP holds.
- Result: 68 write tasks are performed, 125 are not, and 2 are lookups. Each table row carries the failing conditions as its reason.

## Verifier: grading write tasks

- Owner (10): on write tasks the final reply is never graded.
- Owner (8): the reads the agent makes, and their order, are never graded.
- Owner (15): a performed task needs at least one trace entry with `tool == action` and `ok == true`, plus the exact expected post-state. A not-performed task needs no such entry and post == pre.
- Any successful call (`ok == true`) to a write tool other than the task's action FAILs, on every task. Owner (14) and (9): cancel+rebook instead of modify FAILs, even if the state ends up identical.
- Owner (12): every successful target call must carry the user's values for the arguments the state cannot show.
  - book_room, modify_reservation and request_room_change: the amount.
  - request_room_change: the reason, compared trimmed and case-insensitively.
  - process_guest_checkout: `key_returned is True`.
  - process_guest_checkin: the exact `identification.birthday` string.
  - place_room_service_order: the exact `guest_name`, plus the amount unless the user pays with loyalty_points, in which case the amount is free or may be omitted (owner 7).
- Owner (7) and (17): amounts compare numerically within 1e-9 (240 == 240.0). A bool, a string or a missing amount never matches.
- Owner (12): a failed or refused target call followed by a correct successful one passes. Otherwise the final state decides: a correction that leaves any trace FAILs, and one that leaves none (e.g. an identical repeated check-in) passes.
- The expected post-state is derived from the pre-state with the owner's tool semantics, using the user's values, and must match exactly after normalisation.
- Owner (3): the normalisation does five things.
  - A `None` value or key is the same as `"<None>"`.
  - Free-date lists are compared sorted.
  - A booking `room_service` of 0 equals `{}`.
  - Order lines are aggregated per item (summed quantity and price), so item order and split lines do not matter.
  - `identity_document` is compared trimmed and lower-cased.
- Numbers compare with a 1e-9 tolerance, but a bool never equals a number. A missing or extra key anywhere, including a new field on a record, FAILs.
- Owner (9): new ids are free. There must be exactly one new key in bookings, room_service_orders or loyalty_members (for book, order and register). It is renamed to a placeholder before comparing, together with its room_assignment key and its booking_id references. Reusing an existing key is not fresh and fails through the comparison.
- Owner (9): the room is free. The room in post's room_assignment must be one of the rooms of the requested type that hold every needed night in the relevant pre-state. That is after the give-back for modify, and after the `[today+1, co)` give-back for a room change. The expected availability change is then built for that room. Any other room, or `None`, FAILs.
- The room-service counter is expected on the booking of the first room_assignment entry for that room (the tool's rule). In every performed room-service task, that is the ordering guest's checked-in booking.
- Owner (13): a checkout expects the booking deleted, its check-in record deleted, the points credited, the assignment kept and no dates given back.
- If the trace is not a list, it is treated as empty. Entries that are not dicts are ignored. Only `ok is True` counts as a success.
- The verifier wraps everything in try/except and returns FAIL on any internal error. It never raises.

## Verifier: grading the two lookup tasks

- Owner (16): the state must be unchanged, no write call may succeed, and the reply is graded. A missing or empty reply FAILs.
- find_booking_info:0 needs four things:
  - The reply names the booking's room type (single).
  - It contains the booking's status (checked-in, checked in, checked_in).
  - It names no other room type (double, suite, twin, deluxe, penthouse, triple). "double-check" does not count as naming double.
  - It does not negate the status (not / n't / never / yet to / pending / awaiting directly before "check(ed) in"), and does not say no booking was found ("no booking/reservation", "could not find", "not found", "no record", "does not exist").
- For find_booking_info:0, "another status given as the status" means that the first status word within 60 characters after the word "status" (in the same sentence) is not checked-in.
- show_available_rooms:0 needs every room type named, every room listed under its correct type with exactly its free dates, and no room the hotel does not have.
- To check that, the parser finds room ids, type words and dates in the reply. It understands four date forms:
  - ISO dates.
  - Month-name dates, including "Dec 2-6" and "December 2, 3 and 6".
  - "2 December".
  - MM/DD or DD/MM with December inferred.
- Ranges ("to", "through", "until", dashes, "between X and Y") are inclusive. A plain "X and Y" is a list.
- Dates belong to the latest room mention before them. Consecutive room mentions with no dates between them share the next dates. A type mention on a new line ends the current group.
- A room's type is the only type word on its line, or else the nearest type word before it on that line, or else the nearest one before it in the text. A room with dates under more than one type FAILs.
- A number is read as a price, not a room, when "$", USD or a price, rate or cost word comes just before it, or when "per night", "/night", "$" or "dollars" comes right after it. That is how double's price 110 is not read as room 110.
- A 3-digit number that is not a price or date, or any number after "room"/"#", that is not a hotel room FAILs as a room the hotel does not have.
- The reply is parsed room by room. A reply laid out date by date ("on Dec 2: rooms 102, 107, ...") is not understood and FAILs.

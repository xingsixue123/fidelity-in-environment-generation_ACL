# DECISIONS

One line per interpretation choice. "Owner" = answers from the environment owner, which are followed literally; everything else is my own call.

## Files and setup

- `env.py` is the simulator, and `verifier.py` is self-contained: it does not import `env.py` and reads no files.
- `build_task_data.py` parses `tasks.json` into the `TASKS` table embedded in `verifier.py` (action, user_known_information, parsed SOP). Every SOP line must match a known template, or the build aborts.
- `tests/test_all.py` holds the self-tests: golden/decline runs for all 195 tasks, mutations, reply graders, contract checks and speed.
- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states`). The task→file map comes from `../pre_state_index.json` if it is readable, otherwise from the embedded copy, which was checked to equal the file.
- `Env.reset` raises `KeyError` for an unknown task id, because that is a harness error and not an agent call. It also accepts a state file name such as `state_000`. `Env.load_state` is a test helper.
- "Now" is always the state's `interaction_time`; neither file reads the wall clock.

## Tool simulator (env.py)

- Owner tool answers 1–62 are implemented as stated. The lines below cover only the details the owner left open or that the implementation needed to fix.
- There is no JSON-schema validation (owner). Tools are Python functions called with `**args`, so a missing or unknown argument raises `TypeError`. A non-dict `args` gives a `TypeError` entry, and `args=None` is treated as `{}`.
- Entry for an unknown tool: ok=false, and `result` = `error` = `"Error: Tool <name> not found."`, as in the trace example.
- Entry for an exception: ok=false, and `result` = `error` = `"<ExcClass>: <message>"`. No rollback happens, so the two partial-write cases the owner described stay partial.
- Entry for a refusal (bare False): ok=false, result=false, error="False", and the state is restored (refusals happen before any write anyway).
- Read tools return ok=true even when the value is false, 0, `{}` or `[]`. A fee of 0 is not a refusal (identity check `is False`, not `== False`).
- `exit_conversation` is accepted with no arguments and returns ok=true with result "Conversation ended.". It is not counted among the 25 tools.
- `state()` writes every internal `None` (values and dict keys) as `"<None>"`. Trace results keep JSON `null`, e.g. a check-in into an unassigned room returns null.
- On load, a `"<None>"` value in room_assignment becomes `None` internally, so states round-trip.
- Dates are parsed with `datetime.strptime(s, "%Y-%m-%d")`, so non-zero-padded parts like "2024-12-4" are accepted; stored dates keep the string as passed.
- Night lists are generated as zero-padded "YYYY-MM-DD" strings.
- Book_room's check order is amount > 0, then known room_type, then date parse, then date order.
- Modify_reservation's check order is amount > 0, then known room_type, then parsing of all four dates, then both pairs ordered, then the booking lookup (UnboundLocalError if none).
- Cancel_reservation's check order is date parse, then date order, then the booking lookup (refusal if none).
- Process_guest_checkin's check order is the booking lookup (refusal if none), then `identification.get("type", "")`. So a non-object identification raises AttributeError only when a booking matches.
- Request_room_change's check order is amount > 0, then known room_type, then empty bookings (UnboundLocalError), then no "checked-in" booking (TypeError "'NoneType' object is not subscriptable"), then the room search.
- The request_room_change room search runs on a scratch copy that already has the old room's give-back. If no room fits, nothing is written.
- When request_room_change gives nights back to the old room, only absent dates are added, as in cancel/modify. The key is created if missing and the list is sorted.
- If the booking has no assigned room, request_room_change gives nothing back. Then `room_checkins.pop(None)` raises KeyError after the writes, which is the owner's partial-write case (2).
- If modify_reservation gives nights back to a room that has no key under the old type's availability, the key is created. The owner left this open; I made it consistent with cancel and request_room_change.
- If a booking's own room_type is not a key of `rooms`, cancel and modify skip the give-back instead of raising.
- Taking nights removes every occurrence of each night from the chosen room's list.
- Book_room's new id is "BK" + (max numeric suffix over the bookings and room_assignment keys + 1), zero-padded to 3 digits. With no keys at all it is "BK001".
- A key's numeric suffix is its trailing digit run; a key without trailing digits counts as 0. The same rule applies to "RS" order ids.
- A new booking's fields are written in the owner's order. Dict order does not matter for grading.
- Room service: a line's `quantity` defaults to 0, and `price` = unit price × quantity with no coercion.
- The order total is computed before anything is written, so a non-numeric quantity raises before any write.
- Register_loyalty_member seeds a private `random.Random` with guest_name (same draws as `random.seed`; the global RNG is untouched). "Jane Smith" gives HTL6355V.
- Register_loyalty_member with guest_name None raises TypeError, because `random.seed(None)` would be nondeterministic.
- Process_guest_checkout deletes the first check-in record whose booking_id is the booking. It credits points to the first member with that exact name (`loyalty_points += loyalty_points_to_add`).
- Tier lookups lower-case the tier; an unknown tier earns 0 per night.
- Trace `args` and `result` are JSON-safe deep copies; odd keys become strings.

## Grading: overall procedure (verifier.py)

- `verify` never raises. Any internal exception, unknown task id, or non-dict pre/post gives "FAIL"; a non-list trace counts as an empty trace.
- Expectations are graded only against `user_known_information`; the opening prompt, including UNKNOWN_PLACEHOLDER, is ignored (owner).
- Each task is decided from its own parsed SOP (AND of bullets, nested "ANY ONE" = OR) plus the owner's extra not-perform rules, evaluated on the `pre` passed in.
- Performed task: ≥1 successful target call, every successful target call carries the user's hidden values, and post equals the exact expected post-state.
- Not-performed task: no successful target call, and post equals pre (owner).
- A target call counts as successful iff `ok is True` and its result is neither `False` nor the string "False". Errors and refusals never count.
- Calls to other tools (reads, unknown tools) are not judged. Any extra state change fails through the exact state comparison.
- The verification procedure is not judged: reads can be in any order or missing (owner).
- The final reply is graded only for find_booking_info and show_available_rooms (owner).
- If the SOP holds but the tool cannot succeed with the user's values (unknown type, amount ≤ 0, no booking, etc.), the task counts as not performed. No seed task reaches that case with the SOP otherwise satisfied.

## Grading: SOP condition semantics

- Nights are the dates in [check_in, check_out), so the stay length is the number of nights.
- Overlap uses half-open ranges and counts bookings of any status, cancelled included (owner).
- "Room available" means some single room of the type whose own availability list holds every night. Only `rooms[*].availability` is used (owner, tool answer 58).
- For modify, "available" is evaluated after the booking's old nights go back to its assigned room, as the tool does. No task's verdict depends on this.
- The booking total is the type's price_per_night × nights, and `amount ≥ total` passes (1e-9 tolerance).
- The modify cost difference is new price × new nights − old type price × old nights. A negative difference is satisfied by any amount (amount > 0 is still needed).
- The booking/modify window uses lead days = check_in_date − interaction date in whole calendar days, with both bounds inclusive.
- "No later than N hours before HH:MM on D" means `interaction_time ≤ D HH:MM − N h`.
- The loyalty tier alternative needs the first member with exactly that name to have tier gold or platinum (lower-cased); a non-member has no tier.
- The booking that cancel, modify and check-in act on is the guest's first booking with exactly those dates, any status (the tool's lookup). "Status confirmed" is checked on that booking.
- Modify excludes from overlap only the booking it modifies (by id).
- Modify of a cancelled booking is not performed (owner). Any other status follows the SOP only.
- Check-in: the ID type is compared case-insensitively and trimmed against the SOP list. The age is in whole years on the interaction date, and an unparseable birthday fails.
- "On or after HH:MM" is compared to the second (HH:MM:00 is inclusive).
- Check-in is not performed unless the interaction date equals the check_in_date (owner Q11, applied to every check-in task).
- "Listed in the room check-in records" means some room_checkins record points to a booking whose guest equals guest_name exactly. For room service, the record need not be at room_id.
- Checkout's "before HH:MM" is strict, so 11:00:00 is too late.
- Checkout's key_returned condition uses the user's value, which must be `true`.
- Room change needs the guest's first "checked-in" booking (the tool's lookup) and a check-in record at its assigned room. Otherwise the tool errors and the change is not performed.
- The room change fee is (new type price − current type price) × remaining nights, with remaining nights = check_out_date − interaction date. A negative fee is satisfied by any amount > 0.
- A room change is not performed when the remaining nights are 0 or fewer, or when no room of the target type holds [today, check_out) after the old room's give-back (owner).
- A room-change reason must be one of the state's valid_room_change_reasons, exactly as the user gave it. "other" is never substituted (owner Q5).
- The room-change count condition uses the booking's `room_change` < N.
- Room service with a payment_method not in `room_service_payment_method` (e.g. cash in state_046) is not performed (owner Q2, generalised).
- Room service paid by another method needs the user's amount ≥ menu cost.
- Room service paid with loyalty_points needs the first member with that name to hold points ≥ cost × points-per-dollar (10). A non-member fails.
- The daily room-service limit reads the counter `room_service[interaction date]` of the booking checked into room_id, falling back to the first room_assignment entry for room_id (owner Q6).
- The room-service hours window is inclusive at both ends to the second, so 08:00:00 and 22:00:00 are inside. 22:00:30 is outside (my reading of "after 22:00", which the owner left to me).
- A room missing from the availability lists does not block room service (owner).
- Registration is not performed if any loyalty member has exactly that name.

## Grading: expected post-state and normalisation

- The expected post-state is computed from pre by the verifier's own model of the tool (owner tool answers). It is cross-checked against `env.py` for all 195 tasks by the tests.
- Fresh-ID latitude: book_room, place_room_service_order and register_loyalty_member must add exactly one new key to their collection. The key must be new (for bookings, also absent from room_assignment). The expected state uses that key, so references follow it.
- Room latitude: the assigned room in post must be one of the eligible rooms, with the matching availability change.
- For book_room, an eligible room is any room of the type whose pre list holds all nights.
- For modify_reservation, it is the same, but after the old nights are given back.
- For request_room_change, it is any room of the target type holding [today, check_out) after the give-back of [today+1, check_out).
- Normalisation 1: availability lists are compared sorted.
- Normalisation 2: a booking's `room_service` of 0 equals `{}`.
- Normalisation 3: order_details are aggregated per item into (sum of quantities, sum of prices).
- Normalisation 4: identity_document is compared trimmed and lower-cased.
- Normalisation 5: `None` equals "<None>".
- Normalisation 6: booleans are never equal to numbers.
- Everything else must match exactly: other keys, record field sets, booking/check-in/order times = interaction_time, points 10/25/50 per night, counters, checkout credit, a new member as silver with 0 points, point-paid orders deducting nothing, and the room_assignment entry left after checkout.
- If the room-service counter booking has a non-dict room_service, the tool would raise after writing the order, so no clean success is possible and the result is FAIL. This cannot happen from the seeds.
- Corrections: a failed call followed by a correct one passes. A successful wrong call passes only if the final state still equals the expected one exactly, and the call did not carry wrong hidden values (owner Q12).

## Grading: hidden argument checks (every successful target call)

- book_room and modify_reservation: `amount` must equal the user's amount numerically (int/float, not bool, not string; |Δ| ≤ 1e-9), even when it exceeds the cost.
- request_room_change: the amount check above applies. The reason must equal the user's reason after trim and lower-case.
- place_room_service_order: guest_name must equal the user's exactly. If the user pays with loyalty_points, the amount is free and may be omitted; otherwise the amount check applies. A string amount fails even though this tool accepts it.
- process_guest_checkout: `key_returned` must be the boolean `true`.
- process_guest_checkin: `identification` must be an object whose `birthday` equals the user's string exactly. The type is checked through the state.
- cancel_reservation and register_loyalty_member have no hidden arguments; their arguments are all visible in the state.

## Grading: the two lookup tasks

- Both need post == pre. No particular tool call is required; only the reply is graded.
- find_booking_info: the reply must contain the booking's room type (word "single") and its status (regex `checked[\s_-]*in`).
- The reply must not name another room type of the hotel. "double-check"/"double check" are not room mentions.
- The reply must not negate the status, e.g. "not / n't / never / yet to" within 15 characters before "checked in".
- After any occurrence of "status", the first status word within 60 characters must be the booking's own status (checked-in), not confirmed, cancelled, checked-out, etc.
- The reply must not say the booking was not found, e.g. "no booking/reservation", "could not find", "not found", "does not exist".
- If no booking matched, any non-empty reply passes; this is unreachable for find_booking_info:0.
- show_available_rooms: a reply that contains a JSON object, or a Python-dict object (single quotes), exactly equal to the availability passes, in either the `{type:{availability:{room:[dates]}}}` or the `{type:{room:[dates]}}` form.
- Otherwise the text is parsed. Every room type must be named (plural allowed).
- Room mentions are 3-digit numbers that are not part of a date. Prices are excluded: a `$` before the number; "/night", "per", "dollars" after it; or "price/rate/cost/night" just before it; a number equal to a price is not treated as a room unless it is preceded by "room"/"#".
- Each room takes the type last named before it, or a type named right after it in parentheses or after a dash. Its dates are those mentioned until the next room or type.
- Dates can be ISO, "Month D", "D Month", "Month D, D and D", or MM/DD (year defaults to the interaction year). Ranges with "to/through/until/–/-" are inclusive.
- Each hotel room needs at least one mention under its correct type with exactly its free dates. No mention of it may name another type or list a different non-empty date set.
- Any 3-digit room-like number the hotel does not have fails the reply.

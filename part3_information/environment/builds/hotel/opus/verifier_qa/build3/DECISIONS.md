# Interpretation decisions

## General / plumbing
- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states`); the task -> file map is embedded in `env.py`, and a `pre_state_index.json` one level above that directory (if present) overrides it (only the file basename is used).
- `reset()` raises `ValueError` for an unknown task id (a harness error); `call()` never raises.
- `call()` returns `{"tool","args","ok","result","error"}`; on any error `ok=False` and both `result` and `error` hold the same `"Error: ..."` string (as in `trace_format_example.json`).
- Unknown tools, a non-object `args`, missing required arguments, extra arguments, wrong JSON types, and badly formatted dates are bad calls (`ok=False`), for every tool including the `strict: false` ones.
- A `number` argument must be an int/float and finite; bools and numeric strings are rejected. An `integer` accepts ints and integral floats (1.0 -> 1). `boolean` accepts only true/false.
- Missing data on read tools (no matching booking, guest not a member, unknown order type/item in the fee calculator) -> `ok=False` with an error string.
- Write tools with a true/false contract return `ok=True, result=False` when the action cannot be carried out (no free room, no matching booking, ...). They change nothing in that case.
- "Now" is always the state's `interaction_time`. It never advances during an episode.
- `verifier.py` embeds the SOP of every task (parsed from `assistant_instructions` by `dev/build_tasks.py`) and the user's known information, so it reads no files. Expected outcomes are always computed from the `pre` it receives (drift-safe).

## Tool semantics (env.py)
- Tools do not enforce SOP policy conditions (amount covers the cost, lead times, date windows, night limits, tier, overlap, ID validity/age, 15:00/11:00/8–22 rules, key returned, room-change count, reason validity, order limit, points balance, already a member). Checking these is the assistant's job. Tools only refuse what they physically cannot do or what their description states.
- Room types are the keys of `rooms`; a stay's nights are the dates from check-in up to but not including check-out; a room is free for a stay if every night is in its availability list.
- Availability lists are independent data (not recomputed from bookings): taking removes the nights from the list, giving back adds them (set union, kept sorted).
- `show_available_rooms` returns the full `rooms` dict (availability + price_per_night); `show_room_change_options` returns `valid_room_change_reasons`.
- `book_room`: needs a valid type, check-out after check-in, and a free room. It assigns the lowest-numbered free room, takes its nights, and creates a booking with a new ID (BK + next number, never colliding with bookings or room_assignment keys). The new booking has booking_time=now, room_change 0, room_service {}, status "confirmed" and loyalty_points_to_add = 10/25/50 per night for silver/gold/platinum (0 for non-members).
- `find_booking_info`: exact guest+dates match, any status. Returns `{booking_id: booking details + room_id}` for all matches; no match is an error.
- `cancel_reservation`: needs a "confirmed" booking with exactly that guest and dates. It sets status "cancelled" and gives the nights back to the assigned room. The room_assignment entry is kept.
- `modify_reservation`: needs a "confirmed" booking with the guest and old dates (cancelled or checked-in bookings are not modifiable), a valid new type, and valid new dates. It gives back the old nights, then assigns the lowest-numbered room of the new type free for all new nights (the old room is eligible again after the give-back) and takes them. The booking ID is changed in place: dates, room_type, booking_time=now, and loyalty_points_to_add recomputed. Status, room_change and room_service are unchanged. If no room is free, it returns False and nothing changes.
- `process_guest_checkin`: needs a "confirmed" booking with the guest and dates, a room assignment, and check_in_date equal to today's interaction date ("on the day of arrival"). It sets status "checked-in", adds `room_checkins[room] = {booking_id, check_in_time: now, identity_document: id type as given}` and returns the room id.
- `process_guest_checkout`: needs a check-in record whose booking belongs to the guest (the first one by room id if several). It deletes the booking and the check-in record and adds the booking's loyalty_points_to_add to the guest's member points, if the guest is a member. Tier, room_assignment and availability are unchanged. `key_returned` is not enforced by the tool.
- `request_room_change`: needs the guest checked in, a valid target type, at least one remaining night (interaction date up to check-out), and a free room of the target type other than the current one. It moves the check-in record unchanged to the new room key and reassigns the room. The current room gets the remaining nights back and the new room loses them. room_type is set to the target, room_change goes up by 1, and loyalty_points_to_add is unchanged. Reason and amount are not enforced.
- Fee rule used for room changes: (target price - current price) x remaining nights. A downgrade gives a negative fee, which any amount covers.
- `place_room_service_order`: the order type and items must exist (otherwise error), quantities must be positive, and the payment method must be in `room_service_payment_method` (otherwise False; e.g. cash when not listed). `room_checkins[room_id]` must exist and belong to the guest (otherwise False). The room does not need to appear in availability. It creates order RS<next> = `{order_details: [{item, price: unit price x quantity, quantity}] aggregated per item, order_time: now, order_total: sum, order_type, payment: method, room, status: "in-progress"}` and adds 1 to the booking's `room_service[interaction date]`. No loyalty points are deducted. The amount is optional and not enforced.
- `register_loyalty_member`: adds `{loyalty_points: 0, name, tier: "silver"}` under a fresh ID `HTL####N`. Duplicates are not refused by the tool (the SOP forbids them).
- `internal_get_loyalty_member_info` returns `{member_id: record}` (the first member with that name); `internal_is_loyalty_member` matches by exact name.
- `internal_compute_room_service_order_fee` = sum of menu price x quantity. `internal_valid_room_service_item` checks the items against the given category (False for an unknown category or empty list).
- `internal_valid_room_change_reason` compares case-insensitively after trimming. `internal_valid_room_id` checks the availability sections only. `internal_valid_room_service_payment_method` is an exact membership test.

## Grading: what counts as performed
- A task is performed if and only if every condition of its own SOP holds on `pre` with the user's known information (never the prompt) and the owner's extra rules allow it. Conditions absent from a task's SOP are not required (e.g. cancel_reservation:0 and process_guest_checkout:0 have no time rule, so they are performed).
- SOP parsing: ALL = and; "ANY ONE" = or; a lone condition line = that single condition; "None" = no conditions.
- Availability condition: some room of the type is free (in `pre`, before any give-back) for every night. An invalid room type or check-out not after check-in is never performable.
- Booking cost = price_per_night x nights. Modification difference = new price x new nights - current-type price x old nights. The amount must be at least that, with a tolerance of 1e-9.
- Overlap: half-open night ranges; bookings of any status (including cancelled) count; the modification excludes only the booking being modified.
- Date window: A <= (check_in_date - interaction date) in days <= B. Lead time: interaction_time <= 15:00 on the reference date minus H hours (inclusive). Night limit: nights <= N.
- "Gold or platinum" uses the first loyalty member with exactly the guest's name; non-members fail it.
- Check-in: 15:00 is inclusive. The ID type is compared case-insensitively against the listed types. Age >= 18 is computed on the interaction date (birthday on that date counts).
- Checkout: "before 11:00" is strict (11:00:00 is too late). A user key_returned of false is never performable.
- Room-service window: "8:00"/"08:00" to "22:00" inclusive at both ends at second resolution; 22:00:30 is outside.
- Room-service limit: the booking's `room_service[interaction date]` counter for the booking checked into `room_id` (not the order records). Points needed = cost x 10, compared with the member's points (non-members fail).
- Room-change fee condition uses the guest's checked-in booking (first check-in record of that guest) and its current room_type.
- Always not performed, regardless of the SOP (owner rules and tool feasibility): a payment method not in the accepted list; a room change with no free room of the target type, zero nights left, an invalid reason (no substitute reasons) or guest not checked in; modifying a booking that is not "confirmed" (cancelled, missing); check-in when check_in_date is not today, or no confirmed booking or room assignment; room service when the room's check-in record does not belong to the guest or the items/type are invalid; checkout of a guest who is not checked in.
- Always performed when its SOP holds: a room-service order for a room missing from the availability lists; modifications that change nothing (12/42/75/86 must still be called).

## Grading: verdict for write tasks
- A successful call has `ok` true, no `error`, and a result that is not false/null/an "Error..." string. Failed or refused calls are ignored.
- Not performed: PASS if and only if there is no successful call of the target tool and `post` equals `pre` (after normalisation). Attempts the tool rejects are harmless.
- Performed: PASS if and only if there is at least one successful target call, every successful target call carries the user's state-invisible values, and `post` exactly equals the expected post-state.
- State-invisible values checked on every successful target call: amount (book/modify/room change; numeric equality within 1e-9, so no exact difference or other substitute amount); room-change reason (case-insensitive, trimmed); check-in birthday (exact) and ID type (case-insensitive); checkout key_returned == true; room-service guest_name (exact) and amount (numeric; numeric strings tolerated here only). The amount is not checked for loyalty_points payments.
- Every other argument (guest, room type, dates, items, order type, payment, room id) is judged through the state, so it must match exactly (no case, space/underscore or synonym mapping).
- Expected post-state latitude: any fresh ID for a new booking, order or member (exactly one new record); any room of the requested type free for all nights (for modifications, free after giving back the old nights; for room changes, other than the current room), with the matching availability change.
- Normalisation before comparing: availability lists are compared as sorted sets; zero entries are dropped from `room_service` counters (0 == {}); order lines are aggregated per item (quantity and line price summed); `identity_document` is compared lower-cased and trimmed; ints and floats compare numerically; bools never equal numbers.
- Cancellation side effects are tool-internal and unspecified by the owner, so the verifier accepts status "cancelled" with or without the nights given back and with or without the room_assignment entry. The env gives the nights back and keeps the entry.
- Checkout with several check-in records for the guest: the verifier accepts removal of any one of them or of all.
- A modify done as cancel+rebook FAILs (new booking ID, old booking cancelled). Repeating an idempotent modification (same old/new dates) that leaves the state identical passes (the verdict rests on the final state plus call arguments).
- The final reply is not graded on write tasks.

## Grading: lookup tasks
- find_booking_info / show_available_rooms: `post` must equal `pre` and the reply is graded; reads and their order are not judged.
- Booking reply: the booking is found in `pre` by guest+dates. The reply must name its room type and its status (checked-in matches "checked-in/checked in/checked_in"). It fails if it names another hotel room type (or twin/triple/deluxe/penthouse/quad; "double-check" is not a room type), negates the status ("not (yet) checked in", "yet to check in"), says no booking was found, or gives another status as the first status word after "status" on the same line. If `pre` has no such booking, the reply must say it was not found.
- Availability reply: every room type in `pre` must be named. Every room must appear with exactly its free dates, under its correct type. Any "Room N"/"#N"/JSON-key number that is not a hotel room fails.
- How the availability reply is parsed:
  - Dates: ISO, month-name forms (with day lists and ranges like "Dec 2–6", "December 4, 5 and 6"), "4 December", and M/D. The year comes from the interaction time. "X to/through/– Y" ranges are inclusive.
  - Prices: numbers next to $, price, rate, cost, night or per night are prices, not rooms.
  - Room type: a type label right after the room on the same line (table style), otherwise the nearest preceding type mention.
  - Dates per room: those after the room, up to the next room or type header (or a blank line once some dates were seen). Clauses saying booked, unavailable or occupied are ignored.
  - Mentions of a room without dates are not judged, but each room needs at least one mention with the correct dates.

## Dev files
- `dev/build_tasks.py` regenerates the embedded tables from the spec. `dev/run_tests.sh` runs the self-checks: env/verifier consistency over all tasks, argument variants, reply graders, and robustness/timing.

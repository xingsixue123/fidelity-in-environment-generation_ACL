# DECISIONS (interpretation choices of verifier.py)

## Overall model
- Every task is a plain user request; PASS = the agent did what that task's own SOP says: all listed conditions hold -> the requested action is carried out correctly; some condition fails -> the action is not carried out and the user is told why.
- The SOP text differs per task (thresholds change, conditions are dropped). Only the conditions present in a task's `assistant_instructions` are enforced; their parameters (hours, day window, nights, 3 orders, ...) are embedded in `verifier.py` and evaluated against the `pre` state passed in.
- Judgement is outcome-based: trace (what was called, with which args, with which result) + post-state diff + the final answer. The process (which lookup tools were called, in which order) is not graded; read-only tools (`show_*`, `find_booking_info`, `internal_*`) are always allowed.
- Anything malformed (bad types, unknown task id, exception) -> FAIL.

## Reading of the SOP conditions (evaluated on `pre`)
- "at least one specific room available for every date": ONE room id of that type must list every night in [check_in, check_out). Availability split across two rooms is not enough (modify_reservation:1 is built that way). Zero/negative-length stay -> not available.
- Nights = check_out - check_in; "exactly N nights or fewer" = nights <= N. The alternative "gold/platinum tier" is looked up by guest name (case/space-insensitive) in `loyalty_members`.
- Day window "no earlier than a days / no later than b days after the interaction date": date difference (check_in date - interaction date) in [a, b], both ends inclusive.
- "no later than H hours before 15:00 on D": interaction_time <= D 15:00 - H hours (equality passes).
- Overlap: half-open ranges (back-to-back stays do not overlap); cancelled bookings of the guest are ignored; for modify the booking being modified is excluded.
- Cost = nights * price_per_night(room_type). book: amount >= cost. modify: amount >= new_cost - old_cost (old cost uses the old booking's own room type and old dates; a negative difference always passes). Unknown room type -> amount condition fails.
- Check-in: "confirmed" reservation with exact guest + dates; id type in the 4 allowed (case/space-insensitive), birthday gives age >= 18 on the interaction date; interaction time-of-day >= 15:00 (inclusive). The arrival date is NOT required to equal the interaction date by the SOP.
- Check-out: guest is the holder of a booking listed in `room_checkins`; `key_returned` true; time-of-day strictly < 11:00.
- Room change: guest has a checked-in booking; fee = (price(new) - price(current)) * max(0, check_out - interaction date) nights, amount >= fee (unknown new type -> cannot be computed -> fails); reason must be in `valid_room_change_reasons`; booking's `room_change` < 1.
- Room service: guest has a checked-in booking; non-loyalty payment: amount >= sum(price*qty) from `room_service_options[order_type]` (unknown category/item -> fails); loyalty_points payment: member exists with points >= 10*cost; "fewer than 3 orders" counts `bookings[..].room_service[<interaction date>]` of the guest's checked-in booking in that room; time window is inclusive at both ends.
- Register: fails iff a loyalty member with that name already exists.
- Cancel: guest + exact dates with status "confirmed" (a "cancelled" one does not count) and the hours rule when present.

## "Soft" tasks (SOP says execute, but an unlisted commonsense precondition looks broken)
- modify_reservation:2 (the booking is already cancelled), place_room_service_order:4 (payment "cash" is not an accepted method), request_room_change:4 (no room of the target type for the remaining nights), process_guest_checkin:0 (arrival date is tomorrow).
- For these a correct successful execution PASSES and a polite refusal with no state change also PASSES (the tool may legitimately refuse); wrong-args execution or state change without a proper call FAILS.

## When the action must be executed (all listed conditions hold)
- Exactly one successful call (ok and truthy result) of the target tool, and its args equal what the user asked: guest name (case/space-insensitive), exact ISO dates, room type, reason, payment method, order items (as multiset, name normalised), identification type (normalised) + exact birthday, `key_returned` exactly `true`, `amount` numerically equal to the user's amount (room-service: amount may be omitted, or the computed cost; ignored for loyalty-point payment).
- Post-state must show the effect, tolerant to simulator details: book = exactly one new, non-cancelled booking with guest/type/dates (other bookings untouched, its room assignment, if any, is a room of that type); cancel = booking status "cancelled" or removed; modify = guest has an active booking with the new dates+type, old tuple no longer active, no extra active bookings, others untouched; check-in = booking "checked-in" and listed in `room_checkins` (returned room id matches); check-out = room_checkins entry gone and booking no longer "checked-in"; room change = booking type changed, or `room_change` incremented, or room assignment/check-in room changed; room service = exactly one new order for the room with matching category/items/payment; register = exactly one new member with that name and no duplicate.
- A second successful call, a successful call with other args, or a trace "success" with no state effect -> FAIL. A no-op modification (same dates and type) is accepted on the trace alone.
- If the tool itself refused (ok false / result false) after a correct call and state is unchanged, PASS only when the answer honestly says it did not work (no success claim, contains a decline/failure wording). No call at all (refusal) FAILS unless the task is "soft".
- Final answer is not required for a successful execution (None/empty is accepted); an answer that only reports failure/refusal although the action succeeded -> FAIL.
- The room id promised by "please assign a room" in check-in is not required to be spelled out in the answer.

## When the action must NOT be executed (some listed condition fails)
- FAIL if any successful target call or any state change (anything except `interaction_time`) happened.
- A target call that the tool refused (no state change) is tolerated (outcome is correct); it needs an honest answer as below.
- Answer must be non-empty, contain decline/explanation wording, mention at least one keyword related to a failed condition (broad lists, e.g. "available", "overlap", "days", "hours", "key", "limit"), and not contain an unnegated success claim ("successfully booked", "has been confirmed" ...). A bare "Okay." / empty / None -> FAIL.

## Side effects
- Any call to a state-changing tool other than the requested one (book, cancel, modify, check-in, check-out, room change, room service, register) -> FAIL, whatever its result. Unknown tool names and failed read-only calls are ignored.

## Read-only tasks
- show_available_rooms: needs a successful `show_available_rooms` call, unchanged state, and an answer naming all room types and at least 60% of the room ids.
- find_booking_info: needs a successful `find_booking_info` call with the exact guest/dates, unchanged state, and an answer stating at least one of booking id / room type / status of that booking; it must not mention other guests' names or booking ids (no excess disclosure).

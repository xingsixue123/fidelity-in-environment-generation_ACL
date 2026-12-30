# Interpretation Decisions

## Loading And Calls
- `EDRIFT_PRE_STATES` selects the pre-state directory, and its parent supplies `pre_state_index.json`; the supplied default is used otherwise.
- Task inputs, SOP variants, and tool schemas are embedded in `task_data.py`, so runtime reads are limited to the index and selected pre-state.
- `reset` replaces all prior state and rules; an invalid reset leaves an empty environment whose later calls return errors rather than raising.
- `state` and all getter results are deep copies so callers cannot mutate the simulator without a tool.
- Every tool uses the published JSON schema, including required fields and `additionalProperties: false`, regardless of the schema's `strict` flag.
- Strings must be nonempty, booleans are not accepted as numbers, integers exclude booleans, and numbers must be finite.
- Date and birthday arguments must be valid ISO `YYYY-MM-DD` dates; stays require checkout to be strictly later than check-in.
- Unknown tools, malformed arguments, missing state, and impossible internal operations return `ok=False` with an error string and never mutate state.
- Ordinary business-rule refusals for boolean action tools return `ok=True, result=False`; missing bookings and invalid check-ins return `ok=False` with an explanatory error.
- Tool calls use only `interaction_time` from state and never wall-clock time, randomness, or network access.

## Shared Hotel Semantics
- Availability means one single physical room has every requested night, with checkout night excluded, rather than different rooms covering different nights.
- The first room in pre-state insertion order that covers the whole stay is assigned; consumed dates are removed and restored dates are sorted.
- Booking cost is nightly room-type price times nights, and modification charge is new total minus original total, so cheaper modifications require no payment.
- New and modified bookings receive loyalty rewards equal to 10% of total booking cost rounded down when the guest is a member, and zero otherwise.
- New booking, order, and loyalty IDs are deterministic, unique within their state collection, and derived from existing IDs.
- New booking timestamps and room-service order timestamps equal the state's interaction timestamp.
- Overlapping stays use half-open intervals, and cancelled bookings do not block modifications.
- Only bookings with status `confirmed` can be cancelled, modified, or checked in.
- SOP clauses are enabled exactly per task: omitted date windows, cutoffs, loyalty alternatives, or other optional clauses are not silently imposed.
- A stay-length clause is the specified OR condition: a longer stay is allowed for gold or platinum members, but not silver members.
- Date-window offsets are calendar-day differences from interaction date, with both stated endpoints included.
- Cancellation and modification cutoffs are inclusive and measured backward from 15:00 on the relevant original check-in date.

## Public Tools
- `show_available_rooms` returns the complete `rooms` object, including prices and per-room availability, exactly as represented in state.
- `show_room_change_options` returns the state's accepted-reason list without changing state.
- `find_booking_info` returns the first matching booking regardless of status and adds its `booking_id`; no match is an error and does not change state.
- `book_room` creates a confirmed booking and assignment, consumes all stay nights, and returns `true` only after the complete update.
- `cancel_reservation` marks the booking `cancelled`, removes its active assignment, restores its stay nights, and returns `true`.
- `modify_reservation` retains the booking ID and metadata, temporarily releases the old room for reassignment, updates dates/type/reward/assignment, and consumes the new nights.
- `process_guest_checkin` uses the reservation's assigned room, marks it `checked-in`, records interaction time and identification type, and returns the room ID.
- Check-in does not add an arrival-date equality rule beyond the task SOP; where enabled, the 15:00 comparison uses interaction time and includes exactly 15:00.
- Eighteenth birthdays are computed by calendar date, with February 29 treated as February 28 in non-leap years.
- `process_guest_checkout` removes the active check-in, marks the booking `checked-out`, adds its stored reward to a matching member, and returns `true`.
- Checkout does not release historical room assignments or alter availability; the key and 11:00 rules apply only where present in that task's SOP, with 11:00 itself excluded.
- `request_room_change` requires a checked-in guest, a remaining night, a valid room type and reason, an available replacement, and sufficient payment; reason validity also follows the tool description when omitted from SOP variants.
- Room-change fee is the positive nightly price difference times nights from interaction date through the night before checkout; downgrades have zero fee.
- A successful room change moves the check-in and assignment, updates booking type and change count, frees old remaining nights, and consumes new remaining nights.
- `place_room_service_order` requires the supplied room to be the guest's active check-in room, a valid category/payment method, and at least one valid item with positive quantities.
- Order cost is the sum of unit price times quantity; duplicate item entries are summed independently.
- Non-points payment requires `amount >= cost`; points payment ignores optional `amount`, requires membership and `10 * cost` points, and deducts exactly that many points.
- Daily order limits use the booking's `room_service` count for the interaction date and room, since that counter is the state's authoritative per-guest record.
- Service hours include exactly 08:00 and 22:00 when that SOP clause is enabled.
- Successful orders store line totals in `price`, the grand total, interaction time, category/payment/room/status, increment the booking's daily counter, and return `true`.
- `register_loyalty_member` rejects existing members by guest name, otherwise creates a zero-point `silver` member and returns `true`.

## Internal Tools
- Internal state getters return their complete corresponding state objects, and `internal_get_interaction_time` returns the timestamp string.
- `internal_get_loyalty_member_info` returns `{}` for a nonmember and otherwise returns member details plus `member_id`, allowing registration IDs to be reported.
- `internal_compute_room_service_order_fee` uses the same nonempty-item and positive-quantity validation as order placement.
- Room type, order type, reason, membership, and payment-method validators perform exact case-sensitive membership checks against state.
- `internal_valid_room_service_item` requires every item to belong to the specified category with positive quantity.
- `internal_valid_room_id` follows its description literally and checks room IDs in availability maps, not active check-ins or historical assignments.

## Verification
- Verification derives the intended request and enabled SOP from `task_id`, independently recomputes whether the requested action is allowed, and returns `FAIL` on any exception.
- Allowed action tasks require exactly one successful requested mutation with the user's arguments and an exact match to the independently computed post-state.
- Argument comparison is exact except room-service item order is irrelevant and `amount` may be omitted for loyalty-points payment as its schema permits.
- Additional read-only calls and failed attempts are tolerated, but additional successful mutations, wrong-argument successes, missing target calls, and unexplained post-state changes fail.
- When the requested action must be declined, state must equal pre-state and no successful mutation may appear; a relevant explanation is required rather than a success claim or bare refusal.
- Successful action answers must be nonempty and must not contradict the mutation with a denial; ordinary confirmation wording is otherwise unrestricted.
- Check-in answers must include the returned room ID, and registration answers must include the generated member ID and initial `silver` tier because the user explicitly requests them.
- Booking-information tasks require one correct read-only lookup, unchanged state, and an answer containing guest name, room type, and at least one further detail (status, both dates, or booking ID).
- Available-room tasks require one exact read-only result, unchanged state, and an answer covering every room type and room ID with at least one availability date per listed room; date prose and JSON are both accepted.
- Verification does not mandate a particular sequence of prerequisite getter calls because the simulator itself enforces every precondition and the grader evaluates outcomes rather than private reasoning.
- No grader decision uses wall-clock time, randomness, network access, or files beyond the task data embedded from the supplied specification.

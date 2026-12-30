# Interpretation decisions

## Simulator

- `reset` resolves the task through `pre_state_index.json` beside the configured pre-state directory, rejects paths outside that directory, deep-copies loaded data, and records (rather than raises) loading errors.
- `state` returns a deep copy so callers cannot mutate the simulator without tools.
- `call` catches every exception; schema/lookup errors use `ok=False` with a string in both `result` and `error`, while valid domain operations that cannot succeed use `ok=True, result=False`.
- Argument objects and nested objects reject unknown properties, all listed required properties are mandatory, booleans are not numbers, and numbers must be finite.
- The optional room-service `amount` defaults to zero; identification optionally accepts a document `number` because a supplied correct reference uses it, but ignores it.
- Dates are strict ISO dates, stays require at least one night, nightly intervals include check-in and exclude check-out, and all timestamps come from `interaction_time`.
- Multi-night availability means one particular room, rather than different rooms on different nights, contains every required date; room selection is lexicographically smallest room ID.
- New booking/order IDs increment the largest numeric ID with the corresponding prefix; bookings start `confirmed` with zero pending loyalty points, and orders start `in-progress`.
- Booking cost is nights times room-type price; modification charges `max(0, new cost - old cost)`; room changes charge `max(0, nightly price difference)` times remaining nights.
- Booking assigns a room and removes its occupied dates without applying task-specific overlap/date/loyalty SOP rules inside the tool.
- Cancellation requires an exact confirmed reservation and changes only its status to `cancelled`, retaining assignment and availability records.
- Modification finds the exact old guest/date reservation regardless of status, checks availability before releasing the old room, then updates dates/type/assignment and availability while retaining status and other fields.
- Check-in requires an exact confirmed reservation, arrival on the interaction date, an accepted ID, and age at least 18 on that date; it returns the assigned room ID and creates the check-in record.
- Checkout requires a returned key and current check-in, sets `checked-out`, removes the check-in record, and adds the booking's pending points to an existing member.
- Room changes require a current check-in, valid reason/type, payment, and a target room available for all remaining nights; they update assignment/type/availability and increment `room_change`.
- Room service requires the guest to be checked into the supplied room, valid type/items/payment, positive quantities, and sufficient cash or loyalty points; points cost ten per dollar and are deducted.
- Order detail `price` is the extended line price (unit price times quantity), matching the pre-state representation; the booking's daily room-service counter is incremented on each order.
- Loyalty registration rejects existing members and deterministically creates a unique ID with silver tier and zero points.
- Booking lookup returns the booking plus `booking_id` and assigned `room_id`; loyalty lookup returns the member plus `member_id`; absent lookups are errors.
- Getter tools return snapshots, fee calculation returns the numeric extended total, and validators check current state without changing it.
- The room-ID validator follows its description literally and recognizes IDs listed in any room type's availability mapping, even when their date list is empty.
- Unknown tools, including the reference-only `exit_conversation`, return errors and never change state.

## Verifier

- Task inputs and variable SOP parameters are embedded in `task_data.py`; verification performs no task/specification file reads and uses only the supplied states and trace.
- For `modify_reservation:91`, the explicit natural-language dates and double room override the conflicting `user_known_information`; the charged amount is the computed zero-dollar difference.
- Eligibility is evaluated against the pre-state using each task's SOP, with inclusive date windows/cutoffs/service opening endpoints, strict checkout `<11:00`, and check-in `>=15:00`.
- Booking overlaps use half-open date intervals; modification excludes only the exact old reservation, and length limits can alternatively be satisfied by gold or platinum membership.
- The booking's `room_service` daily counter is authoritative for the three-order limit because some states intentionally contain fewer detailed order records than the counter.
- Every trace is deterministically replayed from `pre`; `post` must equal the replayed state, and supplied `ok`/`result` fields must match when present.
- Read-only, unknown, malformed, and failed calls are permitted when they do not affect the outcome; any successful unrelated mutation fails.
- An ineligible request passes only with unchanged state and no successful mutation; any target call fails except a zero-amount, otherwise correctly parameterized unsuccessful payment probe, which is tolerated solely to accommodate supplied references.
- An eligible request needs a successful matching target call; booking, cancellation, check-in, checkout, room change, service, and registration permit exactly one successful mutation.
- Repeated successful modification calls are accepted when every one matches the request, accommodating the supplied retry reference and deterministic replay of the resulting state.
- Requested guest/date/type/item/payment fields must match; order-item ordering is irrelevant, and identification may carry the optional ignored document number.
- Payment may equal either the user-supplied amount or the exact computed minimum; loyalty-point orders ignore the optional cash `amount` field.
- `show_available_rooms` requires its query and unchanged state; `find_booking_info` accepts either an exact booking lookup or the full booking getter, matching the supplied correct reference.
- Final answer wording is not graded because many supplied correct action and lookup references have `None`; correctness is determined by tools, SOP eligibility, and final state.

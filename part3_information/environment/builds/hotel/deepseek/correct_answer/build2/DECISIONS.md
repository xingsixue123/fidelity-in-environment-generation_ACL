# Interpretation Decisions

## Environment and state loading

- `EDRIFT_PRE_STATES` defaults to the specified `spec/pre_states` directory; `pre_state_index.json` is looked for in that directory and its parent, with an embedded task-to-filename fallback.
- `reset(task_id)` reloads a fresh deep copy of the task's pre-state; `state()` returns a deep copy so callers cannot mutate internal state.
- Unknown task ids raise `ValueError` in `reset`; `call` before `reset` returns an error result and never raises.
- All "now" values come from the pre-state `interaction_time`; no wall-clock time, randomness, or network access is used.
- Argument validation is strict against `tools.json` schemas: required fields, JSON types, nested objects, `additionalProperties: false`, finite numbers, and `YYYY-MM-DD` date strings are enforced.
- Schema/unknown-tool/malformed-date failures return `ok=False` with the same `"Error: ..."` string in `result` and `error`; unknown tools use the exact format `Error: Tool <name> not found.`.
- Valid-schema but business-level failures (no available room, insufficient amount/points, missing booking/member/check-in, invalid enum value) return `ok=True` with `result=False` (or `{}` for lookup getters), because the action-tool descriptions specify boolean success results.
- All returned payloads are JSON-serialisable copies of state data; internal loops and room selection are deterministic.
- Fixed operational rules (availability, payment/points sufficiency, confirmed/checked-in status, valid ids/reasons/payment methods, arrival/checkout time windows, service hours/counts, room-change eligibility/availability, and same-guest overlap rejection) are implemented in the tools; parameterized SOP rules (date windows, deadline hours, max-night/loyalty thresholds) are not baked into tools and are evaluated only by the verifier.
- Tool descriptions with read-only getters return copies of the relevant state sections (`rooms`, `bookings`, `room_checkins`, `room_service_orders`, `room_assignment`, `valid_room_change_reasons`, `interaction_time`).

## Dates, prices, availability, and identifiers

- Stay intervals are half-open `[check_in_date, check_out_date)`; night count is `(check_out - check_in).days`, and a non-positive stay is rejected.
- Room availability lists are the set of dates a room can be booked for a check-in night; `book_room` consumes those dates, and cancel/checkout/room-change release the appropriate dates again.
- "Available for the room type" means one specific room of that type has every night of the requested stay available, not merely a different room per night.
- When multiple rooms qualify, the lexicographically first qualifying room id is assigned deterministically.
- Only room-type `price_per_night` values are used for booking costs; booking cost is `nights * price_per_night`.
- Modification cost difference is `new_nights * new_price - old_nights * old_price` (a negative difference means no additional payment is required).
- Room-change fee is `(new_room_price - old_room_price) * remaining_nights`, where remaining nights run from the interaction date up to the reservation's check-out date.
- Date-window rules count calendar days from the interaction date to the requested check-in date, inclusive at both bounds.
- Time-deadline rules subtract the stated hours from `HH:MM` on the referenced check-in date and accept equality (`<=`).
- Check-in time is enforced as interaction datetime `>= check_in_date 15:00`; check-out time is enforced as interaction datetime `< check_out_date 11:00`.
- Room-service hours are treated as an inclusive `[08:00, 22:00]` window on the interaction date.
- New booking/order ids are the next numeric id with the existing prefix (`BK`/`RS`), zero-padded to at least three digits (`BK003`, `RS002`).
- Loyalty member ids are deterministic `HTL` + four digits + an uppercase letter derived from SHA-256 of the guest name, with collision retries.
- New loyalty members start at tier `silver` with `0` loyalty points.

## Action tool semantics

- `book_room` requires a valid room type, valid stay dates, an available specific room, sufficient payment, and no overlapping non-cancelled booking for the same guest; it consumes nights, assigns a room, and creates a `confirmed` booking.
- New bookings store `booking_time = interaction_time`, `room_change = 0`, empty `room_service`, and `loyalty_points_to_add = 10 * nights` for enrolled members (else `0`).
- `cancel_reservation` only cancels a matching booking whose status is `confirmed`; it sets status to `cancelled`, removes the room assignment/check-ins, and releases the room's nights.
- `modify_reservation` requires an existing `confirmed`/`checked-in` reservation matching guest and old dates, a valid new room type, sufficient payment, room availability for new dates (treating the booking's own old nights as released), and no overlap with the guest's other active bookings.
- `modify_reservation` updates dates, room type, room assignment, and any checked-in room record; it prefers keeping the current room when the room type is unchanged and preserves `booking_time`, loyalty reward, room-change, and room-service fields.
- `process_guest_checkin` requires a matching `confirmed` reservation, an accepted ID type (`driver_license`, `passport`, `state_id`, `military_id`), age at least 18 on the interaction date, and interaction datetime at or after 15:00 on the check-in date.
- Check-in sets booking status to `checked-in`, writes `room_checkins[room_id]` with `booking_id`, `check_in_time = interaction_time`, and `identity_document = identification.type`, and returns the room id string.
- `process_guest_checkout` requires a guest present in `room_checkins`, `key_returned` true, and interaction datetime before 11:00 on the reservation's check-out date.
- Checkout sets booking status to `checked-out`, removes the check-in and room assignment, adds `loyalty_points_to_add` to the member's points only if the guest is enrolled, and releases any remaining future nights.
- `request_room_change` requires a checked-in guest, a valid room type, an accepted reason, room-change count below 1, positive remaining nights, sufficient payment, and an available room of the requested type for the remaining nights excluding the current room.
- Room change updates the booking's room type and increments `room_change`, moves the room assignment and check-in record to the new room, frees the old room's remaining nights, and consumes the new room's remaining nights.
- `place_room_service_order` requires a checked-in guest, a room id present in some room type's availability and matching the guest's check-in booking, a valid order type/items with positive quantities, an accepted payment method, and sufficient payment/points.
- For `loyalty_points` orders, `amount` is ignored and `10 * order_total` points are deducted; for other payment methods, `amount` must be at least the menu-calculated total.
- Room-service orders require fewer than 3 orders for the booking/room on the interaction date and an interaction time within 08:00-22:00; orders are added as `RS...` records with `order_details` line items `{item, price, quantity}`, `order_total`, `order_time`, `order_type`, `payment`, `room`, and `status: in-progress`, and the booking's per-date counter increments.
- `register_loyalty_member` fails if the guest is already enrolled and otherwise creates one new member record and returns `true`.
- `find_booking_info` returns a flat booking dictionary including `booking_id`, or `{}` if none matches; `internal_get_loyalty_member_info` returns a flat member dictionary including `member_id`, or `{}` if the guest is not enrolled.
- `internal_valid_room_service_item` checks that every item name exists in the specified `order_type` category (and returns false if the category is unknown).
- `internal_compute_room_service_order_fee` returns the summed menu cost and returns `ok=False` for an unknown order type or item.

## Verifier and grading

- The verifier embeds all 195 task ids, their canonical `user_known_information`, and parsed SOP rules; it reads no files and wraps all work so it returns `FAIL` rather than raising.
- `user_known_information` is treated as the canonical user request when the prose prompt conflicts; the verifier never infers target arguments from the prose prompt.
- An action is expected to succeed iff every SOP rule present in that task's constraints holds AND the action's intrinsic/operational feasibility holds against the supplied pre-state.
- For expected-success tasks, there must be at least one successful call to the expected target tool with arguments matching the canonical request (numeric tolerance; loyalty-point orders ignore `amount`; identification compares required type/birthday but ignores extra fields; order items are compared as a multiset) and the post-state must show the intended mutation.
- Cancelled bookings do not block overlap checks; overlap is half-open interval intersection and excludes the booking being modified.
- For expected-failure tasks, no target action may succeed and the post-state must be identical to the pre-state (canonical, order-insensitive comparison); if any SOP-listed rule failed, merely attempting the target tool is also a failure, while a failed target attempt is tolerated when only intrinsic feasibility failed.
- Extra helper calls, failed helper calls, and failed/unknown exit calls are ignored; extra successful target calls are tolerated only if a matching successful call exists and the final state still passes the semantic post-state checks.
- Post-state checks compare unrelated bookings, check-ins, assignments, loyalty members, orders, payment methods, reasons, and interaction time for unintended changes while allowing reasonable implementation variation in generated ids, booking time, loyalty reward field, and optional assignment cleanup.
- For `book_room`, the verifier requires exactly one new matching booking, a valid room assignment of the requested type, consumed booked nights, and no unintended changes elsewhere.
- For `cancel_reservation`, the verifier requires the target booking status to become `cancelled`; retaining or removing the target's assignment is accepted.
- For `modify_reservation`, the verifier requires the target booking's new dates and room type, an assignment in the new room type, and no changes to other bookings or unrelated state.
- For `process_guest_checkin`, the verifier requires status `checked-in`, one matching check-in record for the booking with a matching ID type, matching room assignment, and all other state unchanged.
- For `process_guest_checkout`, the verifier requires removal of the check-in record, a changed non-active booking status, exact loyalty-point increment (when enrolled), and all other state unchanged.
- For `request_room_change`, the verifier requires the requested room type, room-change count incremented by one, the guest still checked in at a valid room of the new type, and no unrelated changes.
- For `place_room_service_order`, the verifier requires exactly one new matching order, a correct computed total and item quantities, the booking's room-service counter incremented once, the exact loyalty-point deduction for points payments, and no unrelated changes.
- For `register_loyalty_member`, the verifier requires exactly one new member for the guest with a non-empty tier and non-negative points, leaving all other state unchanged.
- For `show_available_rooms`, state must be unchanged, a successful `show_available_rooms` call must return the pre-state room dictionary, and the final answer must be non-empty text.
- For `find_booking_info`, state must be unchanged, either a successful matching `find_booking_info` call or a successful `internal_get_booking_details` call must expose the matching booking, and the final answer must be non-empty text.
- Final answer text is required only for the two read-only information tasks; action tasks are graded on tool calls and state, so `answer=None` or a terse answer is accepted when the target action outcome is correct.
- Verifier numeric comparisons use a small tolerance and state comparisons canonicalize dictionary key order and treat list ordering as irrelevant except where item/set multiplicity matters.

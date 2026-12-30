# Decisions

## Environment tools
- Environment reads only the task's pre-state file (plus the optional one-level-up `pre_state_index.json`); an embedded task-to-state fallback map handles custom `EDRIFT_PRE_STATES` directories.
- All tool arguments are validated strictly against the supplied schemas: required keys, no extra keys, exact JSON types (`number` excludes booleans, `integer` excludes booleans, `boolean` requires bool), and `YYYY-MM-DD` date strings.
- Unknown tools, schema violations, malformed dates, and internal lookup/compute failures return `ok=False` with the same `"Error: ..."` string in `result` and `error`; business refusals return `ok=True, result=False, error=None`.
- A failed/refused call never mutates state; every mutation is computed on a deep copy and committed only on success; `state()` returns a deep copy.
- `book_room` requires valid room type, positive night count, an available room of that type for `[check_in, check_out)`, and `amount >= price_per_night * nights`; it creates a `confirmed` booking with `booking_time=interaction_time`, fresh `BK` ID, computed `loyalty_points_to_add`, empty `room_service`, `room_change=0`, assigns the first sorted eligible room, and removes those nights from availability.
- `loyalty_points_to_add` is `10/25/50` per night for `silver/gold/platinum` and `0` for non-members or unknown tiers.
- `book_room` does not enforce SOP-only overlap, check-in date-window, or nights-limit rules in the tool; those vary per task and are graded by the verifier.
- `cancel_reservation` requires an exact-date `confirmed` booking, sets status to `cancelled`, removes its room assignment, and gives its nights back to that room's availability; it does not enforce the task-specific cancellation deadline in the tool.
- `modify_reservation` requires an existing non-cancelled booking with the exact old dates, a valid target room type, positive old/new nights, and `amount >= new_cost - old_cost`; it releases old nights, chooses the first sorted room eligible after release, takes new nights, updates dates/room type/`booking_time=interaction_time`/`loyalty_points_to_add`, and replaces the room assignment.
- `modify_reservation` leaves `status`, `room_change`, `room_service`, and existing `room_checkins` records untouched; it does not enforce task-specific overlap/date-window/deadline/nights-limit rules in the tool.
- `process_guest_checkin` requires an exact-date `confirmed` booking and `interaction_date == check_in_date`, assigns the already-assigned room (or a free room of the booking's type if none was assigned), sets status `checked-in`, and adds `room_checkins[room_id]` with `check_in_time=interaction_time` and the supplied document type.
- `process_guest_checkin` does not enforce the identification type/age or 15:00 rules in the tool because those are task-level SOP constraints of variable presence.
- `process_guest_checkout` requires a checked-in record for the guest and `key_returned is True`; it deletes the booking and its check-in record(s), credits the booking's `loyalty_points_to_add` to matching loyalty membership(s), leaves `room_assignment` in place, leaves availability untouched, and leaves room-service orders untouched.
- `process_guest_checkout` does not enforce the task-specific before-11:00 time rule in the tool, so early checkout is allowed when a task's SOP omits that rule.
- `request_room_change` requires a checked-in guest, positive remaining nights to `check_out_date`, a valid target room type with at least one room free in the pre-state for all remaining nights, a valid accepted reason (case-insensitive trimmed), and `amount >= max(0, new_price - old_price) * remaining_nights`.
- `request_room_change` releases the remaining nights in the old room, takes them in the new room, replaces `room_assignment`, increments `room_change`, updates `room_type`, and moves the existing check-in record to the new room key while preserving `check_in_time` and `identity_document`; it does not enforce the task-specific `room_change < 1` rule in the tool.
- `place_room_service_order` requires the named guest to be checked in at `room_id`, an accepted `payment_method`, a valid order type and item names, sufficient cash amount (`>= menu sum`) for non-loyalty payment, or sufficient loyalty points (`>= 10 * menu sum`) for loyalty payment; absence of `room_id` from availability lists is ignored.
- `place_room_service_order` creates a fresh `RS` order with `order_time=interaction_time`, `order_total=menu sum`, `status="in-progress"`, `payment=payment_method`, `room=room_id`, and `order_details` aggregated per item where `price` is the line total `menu_price * quantity` (matching existing `RS001`).
- `place_room_service_order` increments `booking["room_service"][interaction_date]` by one and does not deduct loyalty points for point-paid orders; it does not enforce task-specific counter-limit or service-hours rules in the tool.
- `register_loyalty_member` refuses an already-enrolled exact guest name; otherwise it creates a fresh member ID with `tier="silver"` and `loyalty_points=0`.
- `find_booking_info` returns the matching booking's fields plus `booking_id`, or `{}` when no exact match; `show_available_rooms` returns the `rooms` state subtree; `show_room_change_options` returns the valid-reason list.
- Internal getters return state copies (`room_checkins`, `bookings`, `room_service_orders`, `room_assignment`); `internal_get_loyalty_member_info` returns a mapping of matching member IDs to their records (or `{}`); `internal_get_interaction_time` returns the state timestamp.
- `internal_compute_room_service_order_fee` returns the menu sum or `ok=False` for an unknown category/item; `internal_valid_room_service_item` requires every item to exist in the specified order type; `internal_valid_room_change_reason` compares case-insensitively after trimming; `internal_valid_room_id` checks room keys across all room-type availability maps.
- Fresh IDs and room choices are deterministic (no clock/randomness); "now" always comes from `state["interaction_time"]`.

## Verifier: SOP and expected state
- Each task's SOP rules and `user_known_information` are embedded from the specification; verification never reads `tasks.json` or other files.
- Task `user_prompt` is ignored for grading; `user_known_information` is the sole source of guest, dates, room type, amount, identification, order, and reason values.
- All condition thresholds and presence/absence are evaluated from that task's own `assistant_instructions` target-action block (date windows, deadlines, overlap rule, nights limits, counter/time rules, reason rule, count rule, ID/key rules).
- Date-window bounds are inclusive calendar-day offsets from the interaction date; nights are half-open `[check_in, check_out)`; "N nights or fewer" means `<= N`.
- Cost difference for modification is signed `new_cost - old_cost`; room-change fee is `max(0, new_price - old_price) * remaining_nights`.
- Cancellation/modification deadline pass if `interaction_time <= 15:00 on the relevant check-in date - N hours`; check-in time-rule pass if interaction time is at or after 15:00; checkout time-rule pass only if strictly before 11:00.
- The no-overlap rule counts bookings of every status, including cancelled bookings, and uses half-open interval overlap so starting on another stay's check-out day is allowed.
- Check-in additionally requires the interaction date to equal the booking arrival date (so tomorrow-arrival tasks are declined); identification type must be one of the four allowed types (case-insensitive trimmed) and birthday must make the guest at least 18 on the interaction date when the task's SOP includes the ID rule.
- Check-out requires a checked-in record and, when the task SOP includes them, `key_returned is True` and interaction time before 11:00; there is no separate requirement that the interaction date equal the booking check-out date, so early checkout passes when a task omits the time rule.
- Room change additionally always requires positive remaining nights and a target-type room free in the pre-state for all remaining nights (causing zero-night and no-free-room requests to be declined); the user's own reason must be valid even if a task's SOP omits the reason rule.
- Room-service orders count the booking's `room_service` counter for the interaction date (not order records), require the payment method in the state's accepted list, and require the named guest to be checked in at `room_id`; room-id absence from availability does not block the order.
- Room-service service hours are inclusive at exactly 08:00 and 22:00; a time after 22:00:00 (such as 22:00:30) is treated as outside service hours.
- Loyalty points required for a point-paid order are `10 * menu cost`; points are compared without mutating membership points.
- Register-loyalty tasks require the guest not already to be enrolled by exact name.
- Expected post-states are derived from the pre-state by simulating the action's full writes: booking/check-in times, statuses, loyalty points to add/credited, room assignments and check-ins, availability taken/given back, counters, order records, and new members.

## Verifier: normalization and comparison
- Completion requires the exact expected post-state, including all side writes; any unrelated difference fails.
- Fresh IDs are accepted for new bookings, room-service orders, and loyalty members, with references (`room_assignment` keys, `room_checkins[*].booking_id`) mapped consistently; all pre-existing IDs must remain unchanged.
- Any eligible room of the requested type free for all required nights may be assigned, provided the matching availability change and assignment are consistent; for modification, the old room also becomes eligible after its old nights are released.
- Availability date lists are compared sorted; duplicate dates are not normalized away.
- For a new booking, `room_service` equal to `0`, an empty map, or an all-zero map is treated as `{}`.
- Room-service `order_details` are aggregated per item (summing quantities and line prices) and sorted by item name, making item order and duplicate/split lines equivalent.
- Check-in `identity_document` values are compared case-insensitively after trimming; nothing else in state is case-normalized.
- Numeric values compare with tolerance `1e-9`; booleans remain distinct from numbers.
- All other state fields—including times, statuses, guest names, room types, payment methods, order totals, counters, loyalty points, and unmentioned records—must match exactly.

## Verifier: trace handling
- A trace entry is a successful target call only when it targets the task action, is not an error, and reports success (`result is True` for boolean-returning tools; a non-empty assigned room ID for check-in).
- For a performed task, at least one successful target call is required, and the final state must match an expected post-state; neither trace nor state alone suffices.
- For a not-performed task, any successful target call fails, and the final state must be equivalent to the pre-state; no call, declined explanation, or failed/refused attempt all pass.
- Every successful target call is argument-checked against `user_known_information`: amounts numerically within `1e-9` (and non-bool/non-string), exact guest/room/date/order-type/item/payment/room-id values, exact `key_returned` bool, exact birthday, and case-insensitive-trimmed document type and room-change reason.
- Room-service order items are argument-checked after per-item aggregation so order and split lines are accepted; point-paid room-service amount is free and may be omitted; a substituted room-change reason (such as `other`) fails.
- A failed/refused target call followed by a correct successful call passes, while any successful target call with wrong user-visible arguments fails even if later corrected.
- A successful call whose post-state does not match expected fails even if the trace reports success, and a matching post-state without a successful target call fails.

## Verifier: lookup tasks
- `find_booking_info:0` requires unchanged state and a reply that positively states room type `single` and status `checked-in`, does not name another room type (`double`/`suite`), does not negate check-in, does not assert another status as the status, and does not say no booking was found; all other fields/format are free.
- `show_available_rooms:0` requires unchanged state and a reply that names every room type (`single`, `double`, `suite`) and every expected room (`101`, `102`, `107`, `108`, `110`) under its correct type with exactly its expected free-date set; date order/format/ranges are flexible, but missing/extra dates, wrong type placement, or any unknown room ID fails.
- Lookup reply parsing accepts JSON/object forms, markdown tables and bullets, inline prose, ISO/slash/month-name dates, and date ranges, while still rejecting contradictions and nonexistent rooms.

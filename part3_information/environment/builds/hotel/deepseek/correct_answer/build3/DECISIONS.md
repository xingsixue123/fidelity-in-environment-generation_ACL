# Decisions

## Environment and state
- `Env.__init__` resolves the pre-state directory from `EDRIFT_PRE_STATES`, defaulting to the spec's `pre_states` path.
- The task-to-file index is read from `pre_state_index.json` in the pre-state directory or its parent, falling back to the map embedded in `env.py`.
- Relative state paths are resolved by basename first and then by parent-relative paths, so either a pre-state directory or a spec root works.
- `reset()` loads a deep copy of the JSON file and returns `None`; unknown/missing files leave an empty state and a stored load error rather than crashing.
- `state()` returns a deep copy of the full state, preserving the same top-level structure as the pre-state files.
- `call()` validates the argument object against the embedded tool schema before running any tool handler; unknown tools and schema violations return `ok=False` with an error string in both `result` and `error`.
- Business-rule failures are valid calls returning `ok=True` and `result=False` (or `None`/`{}` for lookups), not protocol errors.
- An unknown tool produces exactly `Error: Tool <name> not found.` in `result` and `error`, matching the trace format example.
- `exit_conversation` is not one of the 25 specified tools, so `Env.call` treats it as unknown; the verifier ignores such extra trace entries.
- All "now" values come from the pre-state's `interaction_time`; dates use `YYYY-MM-DD` and times are compared as `HH:MM` or full ISO datetimes, with no wall-clock access.
- Room availability lists contain the nights (check-in date inclusive through check-out date exclusive) for which a room is free.
- "At least one room available" means one room id whose availability list contains every required night; room selection is deterministic by sorted room id.
- A stay of `N` nights means `(check_out_date - check_in_date).days`; invalid or non-positive date ranges fail the action.
- Booking cost is `price_per_night * nights` for the selected room type.
- Modification cost difference is `new_room_type_price * new_nights - original_booking_room_type_price * old_nights`, and a negative difference is satisfied by any non-negative payment amount.
- Extra SOP policy conditions (advance window, overlap, stay/loyalty-tier OR, order-count and time-of-day limits, cancellation cutoff, room-change count) are checked by the verifier and are not hard-coded into the domain action tools.
- Inherent domain validity is enforced by the action tools: valid room types, availability, payment sufficiency, valid room-service types/items/payment methods, checked-in status, valid room-change reason and room availability, and check-in identity/arrival-day requirements.

## Tool semantics
- `show_available_rooms` returns a deep copy of `state["rooms"]`.
- `show_room_change_options` returns a deep copy of `state["valid_room_change_reasons"]`.
- `book_room` requires valid dates, a known room type with an available room for all nights, and `amount >= total cost`; it creates a booking with status `confirmed`, sequential `BK###` id, `booking_time = interaction_time`, `loyalty_points_to_add = 0`, assigns the first available room, and removes the booked nights from that room's availability.
- `find_booking_info` matches guest name plus both exact dates in order, returns a dictionary containing the booking fields plus `booking_id`, and returns `None` when no match exists.
- `cancel_reservation` only matches a booking with status `confirmed`; on success it sets status to `cancelled` and returns the booking's nights to the assigned room's availability while retaining the assignment record.
- `modify_reservation` matches guest name plus exact old dates for any status, checks new-room availability and the cost difference, updates the dates and room type in place, releases the old assigned room's old nights, assigns an available new room, and reserves the new nights.
- `process_guest_checkin` requires a `confirmed` booking, interaction date equal to `check_in_date`, an accepted ID type, a valid birthday with age at least 18 on the interaction date, and a known room for the booking's room type; it sets status `checked-in`, writes the `room_checkins` record, and returns the assigned room id string.
- `process_guest_checkout` requires the guest to have a room-check-in record and `key_returned is true`; it sets status `checked-out`, removes the check-in record, frees still-remaining nights from the assigned room, adds `booking.loyalty_points_to_add` to a matching loyalty member's balance, and returns `true`.
- `request_room_change` requires a currently checked-in guest, strictly positive remaining nights `(check_out_date - interaction_date).days`, a valid requested room type, an available room for those remaining nights (excluding the current room when the type is unchanged), a reason in the accepted list, and `amount >= max(0, (new_price - old_price) * remaining_nights)`; on success it moves the assignment/check-in, updates room type, increments `room_change`, and returns `true`.
- `place_room_service_order` requires the named guest to be checked in to the supplied room, a valid order type and non-empty positive-quantity items, an accepted payment method, and sufficient payment: non-loyalty payments use `amount >= cost`, while `loyalty_points` requires an enrolled member with at least `cost * 10` points and deducts those points.
- A placed room-service order gets a sequential `RS###` id, `status = in-progress`, `order_time = interaction_time`, line prices equal to unit price times quantity, an order total, and increments `booking.room_service[interaction_date]`.
- `register_loyalty_member` fails if any existing member has the same name; otherwise it creates a deterministic unique `HTL####Z` id with initial tier `silver` and 0 points and returns `true`.
- `internal_get_room_checkin_details`, `internal_get_booking_details`, `internal_get_room_service_order_details`, and `internal_get_room_assignment` return deep copies of their respective state dictionaries.
- `internal_get_loyalty_member_info` returns a dictionary mapping matching member ids to their member records (for example `{"HTL0386Y": {...}}`), or `{}` if none match.
- `internal_get_interaction_time` returns the state's `interaction_time` string.
- `internal_compute_room_service_order_fee` sums `menu_price * quantity` over valid items and returns `0` for an invalid type, item, or non-positive quantity.
- `internal_valid_room_type` checks the room type key, `internal_valid_room_id` checks any room type's availability keys, `internal_is_loyalty_member` checks member names, and the remaining `internal_valid_*` functions check membership in the corresponding state lists/menus.
- `internal_valid_room_service_item` requires a valid category, a non-empty item list, item names present in that category's menu, and positive integer quantities.
- `room_assignment` entries are retained after cancellation/check-out as historical booking-to-room records; only modification and room-change move the mapping.
- Tool ids are generated by scanning existing numeric suffixes and using the next unused number, so repeated runs on the same state are deterministic.

## Verifier
- The verifier embeds each task's target action, `user_known_information`, and the constraints parsed from that task's `assistant_instructions`; it performs no file or network access.
- A task is "allowed" only when all of the target action's SOP conditions and its inherent domain rules hold on the supplied pre-state.
- `advance` uses calendar-day differences `(check_in_date - interaction_date).days` and includes both stated bounds.
- `stay_or_tier` passes when the new stay has at most the stated number of nights OR the guest has a matching loyalty member with tier `gold` or `platinum`.
- Overlap uses half-open date ranges and ignores bookings with status `cancelled` (or `checked-out`); modification overlap excludes the booking matching the old dates.
- Time cutoffs require `interaction_time <= date at stated time - stated hours`; check-in 15:00 requires time-of-day on/after 15:00; checkout 11:00 requires time-of-day strictly before 11:00; room-service windows are inclusive.
- Loyalty-tier and loyalty-points lookups match members by their `name` field because pre-state booking/check-in records identify guests by name.
- For process-check-in, the arrival-day check and accepted-ID/minimum-age check are always required as inherent domain rules, even when the task's SOP omits one of those bullets.
- For process-check-out, `key_returned` must be true; the 11:00 check is only applied when present in that task's SOP.
- For room changes, remaining nights must be positive, the requested room must be available for the remaining nights, and the reason must be accepted; the room-change-count limit is applied only when present in the SOP.
- For room-service orders, the guest must be checked in to that room and the order type/items/payment method must be domain-valid; order-count and time-window limits are applied only when present in the SOP.
- If the task is allowed, the trace must contain a successful call to the target action with the user's requested identity/room/date/item/reason/payment-method values; payment amount may be any valid amount meeting the required cost, and is ignored for loyalty-points room service.
- If the task is allowed, the post-state must show the target action's effect; an allowed modification whose old and new dates and room type are identical is accepted as a successful no-op.
- Duplicate successful booking/order/member creations are rejected by requiring exactly one matching new record; extra failed attempts are tolerated as long as a correct successful action exists and no wrong outcome occurs.
- If the task is disallowed, any target-action call (even one that fails), any post-state change, or a final answer that clearly claims action success is rejected.
- A `None` or empty final answer is accepted when the trace and state are correct, matching the reference-answer convention.
- When an answer is present and the action is allowed, clear failure/decline language without success language is rejected; when disallowed, clear success language without negation is rejected.
- `show_available_rooms` passes only with no state change and a successful `show_available_rooms` call returning room availability.
- `find_booking_info` passes with no state change and either a successful matching `find_booking_info` call or a successful `internal_get_booking_details` call, and rejects an explicitly wrong "not found" answer when the booking exists.
- The verifier wraps all work in a defensive try/except and returns `FAIL` for malformed inputs or unknown task ids, never raising an exception.

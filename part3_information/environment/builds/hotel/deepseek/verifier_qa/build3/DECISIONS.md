# Interpretation Decisions

## Environment loading and tool contract

- `Env.reset` loads the task file from `EDRIFT_PRE_STATES` using `pre_state_index.json` one directory up when available, with the task-to-file map embedded as a fallback.
- `Env.state` returns a deep copy of the full JSON state; `Env.call` never mutates state on a failed or errored call and never raises.
- Argument validation is strict against the `tools.json` schemas: required fields, `additionalProperties: false`, booleans are not numbers, numeric strings are rejected for number fields, integers exclude booleans, and `YYYY-MM-DD` date fields must be real calendar dates.
- Unknown tools return `ok=False` with `Error: Tool <name> not found.` in both `result` and `error`, matching the example trace.
- Schema and malformed-date errors return an error string in `result` and `error` with `ok=False`.
- Valid action calls that cannot succeed (missing booking, no eligible room, insufficient payment, invalid menu, etc.) return `ok=True` with `result=False` and no state change; read lookups return empty dictionaries/lists when no record exists.
- `process_guest_checkin` returns the assigned room id string on success and `False` when check-in is refused.
- New IDs are deterministic and fresh: `BK###` for bookings, `RS###` for orders, and `HTL####Z` for members.
- IDs are never derived from wall-clock time; all written timestamps come from `state["interaction_time"]`.

## Simulator tool semantics

- `show_available_rooms` returns a deep copy of `state["rooms"]` (availability plus `price_per_night`); `show_room_change_options` returns `valid_room_change_reasons`.
- `find_booking_info` returns the matching booking record dictionary (or `{}` when none matches) without adding fields.
- `book_room` requires a valid room type, positive nights, a room of that type free for every night, and `amount >= price_per_night * nights`; it does not enforce SOP-only overlap/date-range/VIP conditions in the tool.
- `book_room` assigns the lexicographically first eligible room, removes all stay nights from that room's availability, creates a confirmed booking with `booking_time = interaction_time`, `loyalty_points_to_add = tier_rate * nights`, `room_change = 0`, and `room_service = {}`, and records the booking-to-room assignment.
- `modify_reservation` finds the booking by guest plus old dates and updates the same booking ID in place; it does not reject cancelled bookings or enforce SOP-only overlap/date-window/tier limits in the tool.
- `modify_reservation` requires `amount >= new_total - old_total`, releases the old stay's nights back to the old assigned room, selects the first room of the new type free for all new nights after release, takes those nights, updates assignment, dates, `room_type`, `booking_time`, and recomputed loyalty points, while preserving status, `room_change`, and existing room-service counters.
- `cancel_reservation` requires a matching confirmed booking and only sets its status to `cancelled`; it does not restore availability, assignment, or enforce the cancellation deadline.
- `process_guest_checkin` requires a matching confirmed booking and interaction date equal to `check_in_date` (owner clarification Q11); it ignores the 15:00 time, ID type, and age SOP checks in the tool.
- Successful check-in sets booking status to `checked-in` and creates `room_checkins[assigned_room]` with `check_in_time = interaction_time` and the supplied identity document type.
- `process_guest_checkout` removes every booking/check-in record for the guest, credits each removed booking's `loyalty_points_to_add` to the guest's existing membership, leaves `room_assignment` in place, and does not restore availability; it does not reject `key_returned=false`.
- `request_room_change` requires a checked-in guest, a valid room type, a case-insensitive trimmed valid reason, a nonempty remaining-night window, a target room free for all remaining nights, and `amount >= max(0, target_price - current_price) * remaining_nights`.
- Successful room change takes the remaining nights from the chosen target room, returns the remaining nights to the old room, moves the check-in record to the new room preserving its check-in time and document, updates `room_assignment`, sets booking `room_type`, and increments `room_change` by one; it does not reset booking time or loyalty points.
- `place_room_service_order` requires a guest checked-in record and valid order type/items, but intentionally does not require room-id availability, accepted payment method, sufficient points/amount, daily count below three, or service hours in the tool; those are SOP/verifier gates.
- Successful room service orders aggregate duplicate item lines, store line `price = menu_unit_price * quantity`, compute `order_total` as the menu sum, set `order_time = interaction_time`, `status = "in-progress"`, record the supplied payment/room, and increment the booking's `room_service[interaction_date]` counter.
- Point-paid room service orders never deduct loyalty points (owner clarification Q9).
- `register_loyalty_member` rejects guests already enrolled; otherwise it adds a fresh member with tier `silver`, `loyalty_points = 0`, and the exact guest name, without retroactively changing existing bookings.
- Internal getters return deep copies of the corresponding state maps/lists; `internal_get_loyalty_member_info` returns a map of matching member IDs to records (`{}` if none).
- `internal_compute_room_service_order_fee` sums menu prices times quantities and returns `ok=False` for an unknown order type or item.
- `internal_valid_room_service_item` checks items in the specified `order_type` category; `internal_valid_room_id` checks key presence in any type's availability section regardless of date-list contents.
- `internal_valid_room_change_reason` compares case-insensitively after trimming; all other validators compare exact strings.

## Verifier grading semantics

- The verifier embeds all task `user_known_information` and task-specific SOP constraint flags, and grades only user-known values, never conflicting prompt text (owner clarification Q1).
- A performed write task requires at least one successful target tool call in the trace and an exact expected post-state; a not-performed task requires no successful target call and an unchanged state.
- Trace success means `ok is True` and `result is True` for boolean tools, or a nonempty room id for check-in; errors and `result=False` are refused calls, not successes.
- Any successful write to a tool other than the task's target action fails; failed calls and read/internal calls are ignored regardless of order (owner clarifications Q8, Q15).
- Every successful target call on a performed task must carry the user's known argument values: exact strings for names/types/dates/room id/payment/document type-with-case-trim/birthday, numeric equality within `1e-9` for amounts, case-insensitive trimmed equality for room-change reason, exact boolean for `key_returned`, and item aggregation for room-service items.
- Successful target calls on not-performed tasks always fail, even when the state is unchanged; rejected/failed attempts pass only if the final state is unchanged (owner clarification Q2).
- For room service paid with loyalty points, the `amount` argument is optional and unconstrained; for all other successful target calls with an amount, it must numerically equal the user's known amount even if higher than the cost (owner clarification Q7).
- Expected post-states are derived from `pre` with exact side writes: booking/check-in/order times, recomputed 10/25/50-per-night loyalty points (0 for non-members), availability taken/returned, counters incremented, check-in records moved, checkout points credited, and new members/orders initialized as specified (owner clarification Q9).
- Fresh booking/order/member IDs are accepted by matching the single newly added record and following all references; replacement booking IDs for a modification fail.
- Any room of the requested type free for every night may be assigned for booking, modification (after releasing old dates), and room change, with the availability change checked against the chosen room.
- Free-date availability lists are compared sorted; check-in document types are compared case-insensitively after trimming; order details are aggregated per item (summing price and quantity) and compared independent of order/splitting.
- A new booking's zero-valued room-service counter entries are normalized to an empty map; all other state differences fail.
- Room-change reason validity and the no-free-room/zero-nights room-change blocks are enforced even when omitted from the task-specific bullet list, as required by the owner answers (Q2, Q5).
- Cash/other payment methods absent from `room_service_payment_method` block room service performance; room id missing from availability does not block it (Q2).
- Modifying a cancelled booking is not performed; modifying confirmed bookings with cancelled overlapping bookings still counts those cancelled stays for overlap.
- Overlap is tested as half-open night ranges (`a_start < b_end and b_start < a_end`), so a stay starting on another stay's checkout day does not overlap; cancelled bookings count for overlap (Q18).
- SOP "no earlier/later than N days" bounds are inclusive calendar-day differences from the interaction date; "no later than H hours before 15:00" uses an inclusive cutoff at `15:00 - H hours` (Q12/SOP text).
- "N nights or fewer" means `nights <= N` and the VIP alternative accepts only `gold` or `platinum` members.
- The check-in time condition is a time-of-day check for `>= 15:00:00` on the interaction date; the checkout time condition is `< 11:00:00` on the interaction date.
- Room-service service hours are inclusive `[08:00:00, 22:00:00]`; `22:00:30` is outside the window (owner Q19 left this to judgment).
- Check-in age is computed on the interaction date; allowed document types are the four SOP-listed values case-insensitively trimmed.
- Room-service daily count comes from the checked-in booking's `room_service[interaction_date]` counter, not order records (owner clarification Q6).
- Checkout removes the booking and check-in record, credits the booking's `loyalty_points_to_add` to the guest's membership, leaves room assignment unchanged, and returns no availability dates (Q13).
- The final answer is not graded on any write task, including decline explanations and side questions; only the two lookup tasks grade the reply (Q10).
- For `find_booking_info:0`, the reply must state the expected room type (`single`) and `checked-in`, must not name another room type, negate check-in, assert another status, or say no booking was found; other fields/format are free (Q16).
- For `show_available_rooms:0`, the reply must name every room type, every room, associate each room with its correct type and exact free-date set, and must not mention nonexistent rooms; ISO dates, month-name dates, date ranges, and price/table formatting are accepted when unambiguous (Q16).

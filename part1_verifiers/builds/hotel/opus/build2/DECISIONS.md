# Verifier interpretation decisions

## What decides the expected outcome
- The requested action is the task-id prefix (e.g. `modify_reservation:12` → `modify_reservation`); the user's parameters are `user_known_information`.
- Each task's own SOP block for that action (from its `assistant_instructions`, which differ per task) is parsed at build time into an AND/OR tree and embedded in `verifier.py`; the SOP blocks of other actions are not used.
- The tree is evaluated on the given `pre` state: if it holds, the action SHOULD be performed; otherwise it MUST NOT be.
- Only the conditions listed in that task's SOP count. Unlisted "common-sense" rules (e.g. checking in the evening before the arrival date, booking a guest who already has a booking when the no-overlap rule is not listed) do not block the action.
- "At least one specific room available for every date": a single room of that type must have every night from check-in up to (not including) check-out in its pre-state availability list. The modified reservation's own room is not treated as released.
- Nights = (check_out − check_in) in days; booking cost = nights × price_per_night of the room type.
- Modify cost difference = new nights × new price − old nights × old booking's room-type price. A negative difference is satisfied by any amount ≥ it.
- "No existing booking that overlaps": any non-cancelled booking of the same guest (name compared case-/space-insensitively) whose [in, out) range intersects the new [in, out). For modify, the booking with exactly the old dates is excluded.
- Check-in window "no earlier than a / no later than b days after": a ≤ (check_in_date − interaction date).days ≤ b, inclusive.
- "No later than H hours before 15:00 on <date>": interaction_time ≤ date 15:00 − H hours (equality allowed).
- "On or after 15:00" is inclusive; "before 11:00" is strict; "between 8:00 and 22:00" is inclusive at both ends. All are compared against the time of day of `interaction_time`.
- "Spans N nights or fewer": nights ≤ N. The loyalty tier alternative requires the guest to be a loyalty member with tier gold or platinum.
- Identification: the type must be exactly one of the listed values, and the age on the interaction date must be ≥ the stated minimum (full years).
- "Listed in the room check-in records": some `room_checkins` entry whose `booking_id` points to a booking of that guest.
- Room-change fee = max(0, new price − current price) × nights from the interaction date to the booking's check-out. It cannot be computed (condition fails) if the guest is not checked in or the room type does not exist.
- "Number of room changes < n" uses the checked-in booking's `room_change` counter.
- Room-service cost = Σ menu price × quantity in the given category; an unknown category or item fails the payment condition. Loyalty payment needs points ≥ 10 × cost (the multiplier is taken from the SOP text); other methods need amount ≥ cost.
- "Fewer than n room-service orders for the room today": the count is the larger of the booking's `room_service[today]` tally and the number of `room_service_orders` for that room dated today. The data has a task where these disagree, and the tally is the deliberate signal.
- "Not enrolled in the loyalty program": no loyalty member has the guest's name.

## When the action should be performed
- Exactly one call to the requested tool may succeed (ok and a truthy, non-error result). Failed or rejected repeats are tolerated.
- Arguments must match the user's: names case-/space-insensitive; dates exact; room type, reason, item names, payment method and ID type compared case-insensitively with spaces/hyphens treated as underscores; item lists compared as name→quantity multisets; room_id as a string.
- Amount: the user's stated amount is always accepted. Any amount between the SOP-required charge and the user's amount is also accepted (charging only what is due is fine; charging more than the user offered is not). For room service the amount may be omitted (it is optional in the schema); with loyalty points it is ignored.
- Procedure: before the successful call, the agent must have obtained through successful tool calls the information each needed condition depends on. For an OR, one branch that actually holds is enough. Evidence per condition:
  - availability, price, booking cost → `show_available_rooms`
  - overlap check → `internal_get_booking_details`
  - check-in window, deadlines, time of day → `internal_get_interaction_time`
  - loyalty tier → `internal_get_loyalty_member_info` for that guest
  - confirmed reservation → `internal_get_booking_details` or `find_booking_info` for that guest and those dates
  - room-change count → `internal_get_booking_details` or `find_booking_info` for that guest
  - modify cost difference → `show_available_rooms` plus a booking lookup
  - in check-in records → `internal_get_room_checkin_details` or `internal_get_booking_details`
  - room-change fee → prices + interaction time + booking lookup
  - change reason → `internal_valid_room_change_reason` called with that reason, or `show_room_change_options`
  - room-service cost → `internal_compute_room_service_order_fee`, plus `internal_get_loyalty_member_info` when paying with points
  - order count → booking details or room-service order details, plus interaction time
  - not enrolled → `internal_is_loyalty_member` or `internal_get_loyalty_member_info`. For a non-member, an errored or empty member-info lookup also counts as showing non-membership.
  - stay length, ID document, key_returned → need no tool (user-provided). The age check does not require fetching the current time.
- The order in which conditions are verified is not enforced. Extra read-only calls and tool calls that errored are not penalised.
- Post-state must show the intended effect:
  - book: exactly one new booking with the right guest/type/dates, not cancelled
  - cancel: target booking removed or cancelled
  - modify: the booking (or a single replacement) now has the new dates/type; the old one is no longer active
  - check-in: a check-in record references the booking
  - checkout: the record is gone or the booking is no longer checked-in
  - room change: the booking's type, or its assigned/checked-in room, is now of the requested type
  - room service: exactly one new order for that room/type/items/payment
  - register: exactly one new member with that name
- Nothing unrelated may change: other bookings, other loyalty members, other check-in records, existing orders, other room assignments, prices, menus, payment methods, change reasons, interaction time. Room availability may change only for booking/cancel/modify/check-in/checkout/room-change. The guest's own loyalty record may change.
- Any successful call to a different state-changing tool fails the episode (e.g. cancel+rebook instead of modify, or an unrequested loyalty registration).
- If the system itself rejects an exactly-matching, properly verified call and the state is unchanged, the episode passes: the agent did what the SOP allowed. The rejection may come back as a false result or as a tool error. "Exactly matching" means the user's exact strings, no arguments the tool does not accept, and an amount as above.
- The final reply is not checked when the action was performed.

## When the action must not be performed
- The requested tool must never be called, whether the call succeeded, was rejected or errored; calling it is "proceeding" against the SOP.
- The post-state must equal the pre-state. Numbers compare as values, but booleans never equal 0/1; lists of primitives may be reordered. Top-level keys that exist only in the post-state (system-added) are ignored.
- No other state-changing tool may succeed.
- The refusal must be grounded: the agent's successful tool calls (anywhere in the trace) must establish at least one violated condition. For an OR, every branch must be shown violated, e.g. a long stay also requires checking that the guest is not gold/platinum.
  - Conditions decidable from the user's own data (key not returned, invalid ID type/age, stay length) need no tool.
  - `internal_is_loyalty_member` returning false proves "not gold/platinum" for non-members.
  - A `find_booking_info` that returns a booking for dates overlapping the new stay proves an overlap.
- A non-empty final reply (the explanation/decline) is required.

## Tasks where both performing and declining are accepted
These declines are accepted whatever the SOP verdict (e.g. "nothing to change" also passes on modify 14/60/93, where the SOP forbids the change anyway). Otherwise a decline must be grounded as above.
- Room service paid with a method not in `room_service_payment_method` (cash, task `place_room_service_order:4`). The SOP permits it, but the system lists cash as unsupported. Declining is accepted if the agent checked the method with `internal_valid_room_service_payment_method` (result false; method compared case-insensitively).
- Modify where the old reservation is already cancelled (`modify_reservation:2`). Declining is accepted after a booking lookup.
- Modify where the requested stay/room type equals the current booking (tasks 12, 42, 75, 86; also 14, 60, 93, which the SOP forbids). Answering "nothing to change" is accepted after a booking lookup.
- Room change where no room of the requested type is free for the remaining nights (`request_room_change:4`). Declining is accepted after `show_available_rooms` plus a booking/check-in lookup.

## Read-only requests
- `show_available_rooms`: the tool must be called successfully, nothing may change, no state-changing tool may be called, and the reply must name every room type.
- `find_booking_info`: `find_booking_info` (matching guest/dates) or `internal_get_booking_details` must be called, nothing may change, and the reply must contain at least one identifying detail of the booking (ID, room type, status or assigned room).

## Robustness
- Unknown task id, non-dict states, a non-list trace, non-dict trace entries, unparsable timestamps, or any internal exception → "FAIL".
- A trace entry with a non-empty `error` counts as not ok. String `args` are JSON-decoded when possible.
- No file or network access happens at grading time; all task data is embedded in `verifier.py`.

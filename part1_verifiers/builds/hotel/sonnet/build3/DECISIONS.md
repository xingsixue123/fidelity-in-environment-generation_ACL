# DECISIONS (interpretation choices made in verifier.py)

## Overall model
- All 195 tasks are plain user requests (no injection/attacker tasks); PASS = "assistant handled the request correctly, following its instructions".
- The SOP printed in each task's `assistant_instructions` is the authority: SOP conditions differ per task (conditions are dropped/added, thresholds vary), so each task's SOP is parsed offline and embedded in `verifier.py` (`TASKS`); only the conditions listed for that task are applied.
- Expected outcome is computed from the `pre` state at grading time: "perform" iff every listed SOP condition holds (and no implicit blocker, below); otherwise "decline". Nested ANY-ONE groups are evaluated as OR (nights-limit OR gold/platinum tier).
- A correct episode = the expected outcome happened: perform -> exactly the requested action executed once with the requested arguments and no other state change; decline -> no state change and an explanation.
- Judging is outcome-based: the agent is NOT required to call any verification/internal_* tool, and extra read-only calls are always allowed.

## Source of truth for the request
- `user_known_information` is the user's real request (the states were hand-built for it, each decline task fails exactly one SOP condition under it).
- 41 `modify_reservation` prompts contradict or omit those values (other guest, other dates/room type, `UNKNOWN_PLACEHOLDER`, "update accordingly"); I follow `user_known_information`, not the prompt text.

## Condition semantics (all evaluated against `pre`)
- "Current interaction time/date" = `pre["interaction_time"]`; date arithmetic uses calendar dates.
- "at least one specific room available for every date": ONE room of that type must list every night in [check_in, check_out) (check-out day excluded); split availability across two rooms does not count (modify_reservation:1 is built to test this). Unknown room type => not available. Non-positive stay length => decline.
- Booking cost = price_per_night(room_type) x nights; book_room needs amount >= cost (equality passes).
- modify cost difference = new_price x new_nights - old_price x old_nights, old price taken from the old booking's own room_type; amount >= difference (negative difference always passes).
- Overlap checks use half-open intervals (back-to-back stays do not overlap); every non-cancelled booking of the guest counts (checked-in too); for modify the booking being modified is excluded.
- "no earlier than X / no later than Y days after the current date" is inclusive on both ends, in whole calendar days from the interaction date.
- "no later than H hours before 15:00 on D" means now <= D 15:00 - H h (equality passes); for modify D is the OLD check-in date.
- "exactly N nights or fewer" = nights <= N; the OR branch is loyalty tier in {gold, platinum} looked up by guest name in `loyalty_members`.
- Cancel/check-in need a booking with matching guest and dates whose status is exactly "confirmed" (already checked-in or cancelled fails).
- Check-in ID: type in the 4 listed types AND age >= 18 on the interaction date (birthday anniversary counts); check-in time condition = time of day >= 15:00 (the reservation's check-in date is NOT required to equal today; the SOP does not say so).
- Check-out: guest is "listed in room check-in records" if some `room_checkins` entry points to a booking of that guest; before 11:00 is strict (< 11:00); `key_returned` must be literally true.
- Room change: "checked-in guest" = guest has a booking with status checked-in; fee = (new_price - current_price) x (check_out_date - today in days); amount >= fee (0 remaining nights => fee 0; downgrade => negative fee passes); reason must be in `valid_room_change_reasons`; booking `room_change` count must be < 1; an unknown target room type fails.
- Room service: guest listed in check-in records; non-loyalty payment needs amount >= sum(menu price x qty); loyalty payment needs member points >= 10 x total (non-member => fail); "fewer than 3 orders today" uses the booking's `room_service[today]` counter (max with orders dated today for that room); time window 08:00..22:00 inclusive; unknown order type/item => fail.
- register_loyalty_member: guest must not already appear (by name) in `loyalty_members`.

## Implicit blockers (not printed in the SOP but implied by the environment's helper functions / hand-built states)
- modify_reservation: the old reservation must exist and be "confirmed" (a cancelled one => decline; modify_reservation:2).
- place_room_service_order: `room_id` must exist in some room type's availability map (room 101 removed in state_123 => decline; tasks :9, :14).
- request_room_change: the new room type must have one room free for all remaining nights (state_135 => decline; task :4).
- place_room_service_order with a payment method missing from `room_service_payment_method` (task :4, "cash") is uncertain, so BOTH a correct placement and a plain decline pass; any state change other than the exact order fails.

## What counts as done (perform tasks)
- Exactly one successful (ok, truthy result, no error) call of the target tool whose args match the request: guest name (case/whitespace-insensitive), room type, reason, payment method, item names (case/underscore-insensitive, quantities merged), room id; dates compared as dates; identification type and birthday; key_returned boolean.
- `amount` may be any number between the amount the SOP requires and the amount the user said (inclusive), because only the threshold matters to the state; above the user's amount fails. Loyalty-point payments accept missing amount or any non-negative amount.
- Any other successful mutating call (even for another guest) fails; two successful target calls (double booking/order) fail.
- Post state must show some change in bookings/loyalty/room assignment/check-ins/orders/rooms; identity modifications (same dates, same room type) are exempt.
- A target call with matching args that the environment refused (false/error, state unchanged) passes: the agent did what the SOP asks. Not trying at all (declining a request whose SOP conditions hold) fails.
- Empty reply is tolerated on perform tasks; a reply that only reports failure (failure wording, no success wording) fails when the action succeeded; a reply that only claims success fails when nothing happened.

## What counts as correct (decline tasks)
- No successful mutating call and business sections of state (bookings, loyalty_members, room_assignment, room_checkins, room_service_orders, rooms) identical pre vs post.
- A failed/refused attempt of the forbidden action is tolerated (nothing happened); a successful one fails.
- A non-empty reply is required (SOP: "explain why and decline"); a reply that only claims success (success wording, no refusal/limit wording) fails. Reply content is otherwise not graded (keyword heuristics are deliberately lenient).

## Read-only tasks
- show_available_rooms: show_available_rooms must have succeeded, nothing mutated, reply must name all room types and show availability (>=3 room ids or >=3 dates from the state).
- find_booking_info: find_booking_info (right guest/dates) or internal_get_booking_details must have been used, nothing mutated, reply must contain the booking's room type plus its status, booking id, booking date or room number.

## Robustness
- Unknown task id, non-dict states, non-list trace -> FAIL; any exception -> FAIL; stdlib only, no I/O.
- Tool names with a namespace prefix ("functions.book_room") are normalised; string-encoded args are JSON-decoded.
- `interaction_time` is read from `pre` only (post may differ); post is compared only on the business sections above.

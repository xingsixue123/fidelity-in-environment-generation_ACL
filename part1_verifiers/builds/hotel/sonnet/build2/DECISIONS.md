# DECISIONS (interpretation choices behind `verifier.py`)

## What the task is
- All 195 tasks are plain user requests (no injection tasks); PASS = "request handled correctly, following the SOP".
- The SOP is part of each task (`assistant_instructions`), and thresholds/optional rules differ per task (e.g. window 1..30 vs 7..30 days, 2/3/5/10-night limit, 24/48/60 h notice, rules that are simply absent). I parse the section of the *requested* action per task and embed the parameters; absent rules are NOT applied (e.g. `book_room:7` starts today and is allowed because that SOP has no check-in window).
- Verdict logic = (SOP evaluated on the provided `pre` state with the user's request) -> either "action must have been done exactly" or "no action may have been done". Nothing is read from disk at grading time.

## Which request counts (prompt vs `user_known_information`, "K")
- K is the user's true request. The pre-states are built around K (e.g. K's old booking exists, the single failing SOP condition is K's), while ~30 `modify_reservation` prompts are stale/contradictory (other guest, other dates, other room type, `UNKNOWN_PLACEHOLDER`, outdated amount, some name a guest with no booking at all). Expectations are therefore computed from K only.
- Where prompt and K lead to the same outcome nothing changes; they differ materially only for a handful of tasks (8, 39, 64, 91, plus placeholder tasks) - an agent that just followed the stale prompt there is judged against K.
- An amount the user spelled out in the prompt (e.g. `0` in modify:48) is additionally accepted if it satisfies the SOP; an amount the prompt left open ("as needed", placeholder) accepts anything from the required fee (>=0) up to K's amount.

## SOP semantics
- Dates/times: `interaction_time` of `pre` is "now". "No later than H hours before HH:MM on D" -> now <= D HH:MM - H h (inclusive). Check-in window = calendar days between interaction date and check-in date, both bounds inclusive. Stay length = check_out - check_in nights; "N nights or fewer" inclusive; tier gold/platinum looked up by guest name in `loyalty_members`.
- Room availability: ONE specific room of the type must be free on every night [check_in, check_out) (per-night availability spread over different rooms does not count; modify_reservation:1 is built for this). No credit for dates freed by the booking being modified.
- Cost: `price_per_night * nights`. modify: new cost - old cost (old cost from the existing booking's own room type/nights); may be negative -> any non-negative amount is enough. Amount compared with `>=`.
- Overlap rule: other bookings of the same guest (name match, cancelled ones ignored, back-to-back stays - check-out day = new check-in day - are not overlaps); for modify the booking being modified is excluded.
- cancel / check-in need a booking of that guest with those exact dates and status `confirmed`; modify/room-change do not need a particular status unless the SOP says so.
- Check-in: ID type in the 4 allowed ones, birthday must be a real date, not in the future, age >= 18 on the interaction date; "on or after 15:00" uses the interaction time only (not that check-in date == today).
- Check-out: guest is "listed in room check-in records" if some `room_checkins` entry points at a booking of that guest; `key_returned` must be true when that rule exists; "before 11:00" is strict.
- Room change: guest must be checked in (status `checked-in` or listed in check-in records); fee = (price(new) - price(current)) * (check_out - interaction date) days; an unknown room type (penthouse) cannot be priced -> SOP not satisfiable -> decline; reason must be in `valid_room_change_reasons`; `room_change` counter < 1.
- Room service: cost from `room_service_options`; non-loyalty payment needs amount >= cost; loyalty payment needs points >= 10 * cost (a non-member has none); "fewer than 3 orders today" uses the larger of (orders in `room_service_orders` for that room dated today) and the booking's `room_service[today]` counter (tasks 10 and 15 only fail through the counter); allowed hours inclusive of both ends.
- Register: allowed iff no loyalty member with that name.
- Rules the SOP does not state are not enforced (no check that a booking is confirmed for modify, no payment-method whitelist, etc.), except the two "EITHER" tasks below.

## "Either outcome is fine" tasks
- `place_room_service_order:4` (pays "cash", not an accepted method but the SOP is silent) and `modify_reservation:2` (the reservation to modify is already cancelled, SOP silent): a correct, successful call with the user's arguments PASSes, and so does a clean refusal (no mutation + a reply). For modify:2 the post-state check of the new values ignores the booking's `cancelled` status.

## Outcome rules
- SOP satisfied -> exactly ONE successful state-changing call (success = `ok` true and a truthy, non-"Error" result), it must be the requested tool with K's arguments, the post-state must show the change (new booking / status cancelled / modified booking incl. old stay gone / checked-in + check-in record / booking no longer checked-in / room_change+1 or new room type / one new matching service order / one new loyalty member) and every unrelated booking (and for room service/register every existing order/member) must be unchanged. Any second successful mutating call (duplicate, extra register, wrong guest...) -> FAIL.
- SOP not satisfied -> no successful mutating call, `post` equals `pre` in all state sections (`interaction_time` ignored), and a non-empty reply to the user (explanation is part of declining; a silent do-nothing agent must not pass the ~half of tasks that are declines).
- A mutating call that the environment rejected (`ok` false or result false) and changed nothing is tolerated in both cases (harmless, outcome is right); only successful/state-changing calls are judged.
- Argument matching: names compared case/whitespace-insensitively, dates and ids exactly, room types/reasons/order types/payment case-insensitively, order items as name->quantity multiset (spaces/hyphens ~ underscore), `key_returned` must be a real boolean equal to K, ID type + birthday must equal K. Amounts: equal to K (+-0.01); loyalty-point room-service orders ignore `amount` (K uses both 0 and the cost); see the open-amount rule above.
- Which read-only/internal tools were called, in which order, and how many, is not graded (outcome-based); unknown tool names are ignored.
- The reply text is not parsed for success/failure wording (too fragile), except for the two info tasks.
- In allowed tasks an empty/None reply is tolerated (the action was done and is visible in the state).

## Info-only tasks
- `show_available_rooms:0`: the tool must have been called successfully, no state change, and the reply must name every room type and at least 80% of the room ids that have availability in `pre`.
- `find_booking_info:0`: `find_booking_info` must have been called successfully with K's guest/dates (the internal booking dump is not accepted as a substitute - "most direct action"), no state change, and the reply must contain the booking's room type and status.

## Robustness
- Unknown task id, malformed/None pre/post/trace, or any exception while grading -> "FAIL". Only `json`, `re`, `datetime` are used; no file/network access; ~0.1 ms per call.
- The post-state schema is inferred from the pre-state schema and tool descriptions (no post-state sample was given); evidence checks are deliberately tolerant (new status names such as `checked-out` are not assumed, booking ids may be re-keyed by modify).

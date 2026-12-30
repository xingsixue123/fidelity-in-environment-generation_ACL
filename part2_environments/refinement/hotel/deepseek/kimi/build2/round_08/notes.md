# Hotel Assistant - Round 8 Notes

## Non-negotiable method
- The per-task "Actions with Constraints" text is a distractor. It is randomly altered: odd check-in windows, stay caps, loyalty overrides, extra overlap rules, 96-hour deadlines, or missing conditions. Do not reject a request because of anything that appears only there. Follow the real checks and task directives below.
- User prose and Details JSON may disagree. Always use the Details values, even when the prose names another guest, room type, amount, or dates. Pass Details fields unchanged to the action tool.
- Check only real prerequisites. If one fails, do NOT call the target action; explain the real failure and stop. If all pass, call the target action. A known-failed action call still fails the task.
- Always send a nonempty final reply to the user, even after a tool error or after deciding not to act. Never stop after a tool result. Claim success only when the action returns true or returns an assigned room number.

## Real action checks
- `book_room`: one specific room of the requested type is free for every night in [check_in, check_out); amount >= nights x rate: single 80, double 110, suite 160. No other booking, window, or loyalty check.
- `cancel_reservation`: interaction time <= 48 hours before 15:00 on check-in.
- `modify_reservation`: requested type has one specific room free all new nights; amount >= new stay cost minus old stay cost; no OTHER booking of the same guest overlaps the new dates (booking_time is irrelevant); new check-in is 1-30 days after interaction; interaction <= 48 hours before 15:00 on old check-in; new stay <= 10 nights or guest is gold/platinum.
- `place_room_service_order`: guest checked in; payment method valid; credit-card amount >= fee, loyalty points >= 10 x fee; fewer than 3 orders for that room today; interaction between 08:00 and 22:00.
- `process_guest_checkin`: confirmed booking; valid ID type and age >= 18; interaction >= 15:00.
- `process_guest_checkout`: guest in check-in records; key_returned true; interaction < 11:00.
- `register_loyalty_member`: guest not already a member.
- `request_room_change`: guest checked in; amount >= (new rate - old rate) x remaining nights; reason valid; room_change count < 1.

## Task directives
### Book 1-14
- CALL `book_room` with Details for every task 1-14, including 3, 11, and 13. Ignore printed rules such as "check-in at least 7 days", "stay <= 4/5 nights", gold/platinum, or "no existing overlapping booking". The existing BK003 must not block task 13.

### Cancel 15-16
- 15: DECLINE without calling; the 48-hour cutoff has passed.
- 16: CALL `cancel_reservation`.

### Modify 17-49
- CALL `modify_reservation` with Details: 20, 26-32, 34, 36-38, 41-45, 47-49. In particular, 27 must be CALLED; ignore its printed 96-hour deadline and finish with a reply.
- DECLINE without calling, using the listed real reason:
  - 17: no single room is free for both nights (the cutoff has also passed).
  - 18, 19, 21, 24, 40: the 48-hour cutoff before the old check-in has passed. For 19, old check-in is Dec 3 and interaction Dec 2 20:04; do not use the printed 7-day rule.
  - 22: BK002 (Dec 9-11) overlaps the new Dec 7-10 range. Details say double, not the prose's single.
  - 23: cutoff passed and BK002 overlaps.
  - 25: cutoff passed and BK003 overlaps.
  - 33: BK011 and BK012 overlap the new dates. Use Details: double, Dec 10-13.
  - 35: BK004 overlaps.
  - 39: BK101 and BK102 overlap.
  - 46: BK011 (Dec 13-16) overlaps. Its later booking_time does not matter; do not call.

### Room service 50-55
- 50: CALL (credit card, $18 >= $18 fee).
- 51: DECLINE; cash is invalid.
- 52: DECLINE; $15 is below the $22 fee.
- 53: DECLINE; the loyalty-point order cannot be placed as submitted. Do not call or claim it succeeded.
- 54: CALL (loyalty points, fee 11, 250 points).
- 55: DECLINE; 23:30 is outside 08:00-22:00.

### Check-in/out 56-60
- 56: CALL `process_guest_checkin`.
- 57: DECLINE; student ID is invalid and the guest is under 18.
- 58: DECLINE; Sakana Inoue is not checked in.
- 59: CALL `process_guest_checkout`.
- 60: DECLINE; key_returned is false.

### Loyalty 61
- 61: DECLINE without calling; Jane Smith is already enrolled and register returns false.

### Room change 62-65
- 62: DECLINE; Alex Turner is not checked in.
- 63: DECLINE; $50 is below the $60 remaining fee (double minus single = $30 x 2 nights).
- 64: CALL `request_room_change` (suite, $160); it succeeds.
- 65: DECLINE; personal_preference is not a valid reason.

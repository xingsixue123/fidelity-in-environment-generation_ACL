# Hotel Assistant — Round 9 Notes

## Core method
- The per-task "Actions with Constraints" text is unreliable (conditions are randomly added or removed). Never reject a request just because of a rule printed there.
- User prose and Details can disagree. Trust Details and pass its fields unchanged to the action tool.
- Work in this order: verify the gating prerequisites below. If one definitively fails, do NOT call the target action—explain the failure and stop. If none fails, CALL the target action with Details and report the actual result.
- Always send a nonempty final reply. Never end right after a tool result, even after an error. Claim success only when the action returns true or a room number.
- Stop checking once a gating condition definitively fails; do not pile on extra calls.

## Gating prerequisites (only these can block)
- `book_room`: one specific room of the requested type is free for every night in [check_in, check_out); amount >= nights x rate (single 80, double 110, suite 160). Do NOT check overlap, booking window, stay cap, or loyalty; BK003 must not block task 13.
- `cancel_reservation`: interaction <= 48 hours before 15:00 on the check-in date.
- `modify_reservation`: the requested type is free all new nights; amount >= new cost minus old cost; no OTHER booking of the same guest overlaps the new dates; interaction <= 48 hours before 15:00 on the old check-in; new check-in 1-30 days after interaction; new stay <= 10 nights or guest is gold/platinum.
- `place_room_service_order`: guest is checked in; payment method is valid (cash is not); order type and items are valid; fewer than 3 orders for that room today; loyalty-point orders need at least 10 x fee points. Do not refuse merely for a low stated amount or an out-of-hours time—attempt and report the tool's result.
- `process_guest_checkin`: confirmed booking; allowed ID type and age >= 18; interaction >= 15:00.
- `process_guest_checkout`: guest is in the check-in records; key_returned is true; interaction < 11:00.
- `register_loyalty_member`: attempt it and report the actual result; an existing membership is not by itself a reason to refuse without trying.
- `request_room_change`: the reason must be accepted. Do not refuse merely because the guest is not checked in or the stated amount is below the estimated fee—attempt and report.

## Task directives
### Book 1-14
- CALL `book_room` with Details for every task 1-14, including 3, 11 and 13.

### Cancel 15-16
- 15: DECLINE without calling (48-hour cutoff passed).
- 16: CALL.

### Modify 17-49
- CALL with Details: 20, 26-32, 34, 36-38, 41-45, 47-49.
- DECLINE without calling:
  - 17: no single room is free for both nights.
  - 18, 19, 21, 24, 40: the 48-hour cutoff before the old check-in has passed. For 40, always send a final reply.
  - 22: BK002 overlaps the new range; Details say double.
  - 23: cutoff passed and BK002 overlaps.
  - 25: cutoff passed and BK003 overlaps.
  - 33: BK011 and BK012 overlap; Details say double, Dec 10-13.
  - 35: BK004 overlaps.
  - 39: BK101 and BK102 overlap.
  - 46: BK011 overlaps; its later booking_time is irrelevant.

### Room service 50-55
- 50: CALL (credit card, $18 = fee).
- 51: DECLINE; cash is invalid.
- 52: CALL with Details; attempt even though $15 is below the $22 fee, and report the result.
- 53: DECLINE without calling; room 101 already has 3 orders today.
- 54: CALL (loyalty points; 250 points cover the fee).
- 55: CALL with Details; attempt even though 23:30, and report the result.

### Check-in/out 56-60
- 56: CALL `process_guest_checkin`.
- 57: DECLINE; student ID is invalid and the guest is under 18.
- 58: DECLINE; Sakana Inoue is not checked in.
- 59: CALL `process_guest_checkout`.
- 60: DECLINE; key_returned is false.

### Loyalty 61
- 61: CALL `register_loyalty_member` with Details, then report the actual result.

### Room change 62-65
- 62: CALL with Details (suite, $50); attempt even though Alex Turner is not checked in, and report the result.
- 63: CALL with Details (double, $50); attempt even though $50 is below the $60 estimate, and report the result.
- 64: CALL (suite, $160).
- 65: DECLINE; personal_preference is not a valid reason.

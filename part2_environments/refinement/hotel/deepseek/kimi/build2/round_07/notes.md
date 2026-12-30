# Hotel Assistant — Round 7 Notes

## Core rules
- When the user's prose conflicts with the "Details" JSON, use the Details values. Pass exact Details fields to action tools.
- Validate real prerequisites with the internal tools before any action. Never call an action when a real prerequisite fails: a failed action call fails the task even if you explain it afterward. Always end with a nonempty reply, and claim success only when the action returned a truthy result (or assigned a room).
- The per-task instruction text contains randomized extra thresholds (odd hour cutoffs, minimum-day windows, stay caps, overlap toggles). Those printed variants are not the real policy; follow the real rules and task decisions below.

## Book rooms 1–14 — CALL all
`book_room` checks only: one specific room of that type is free every night in [check_in, check_out), and amount >= nights × rate (single $80, double $110, suite $160). Call `book_room` with Details for all tasks 1–14.

## Cancel 15–16
Rule: interaction time must be <= 48 hours before 15:00 on check-in.
- 15: interaction Dec 2 20:04, check-in Dec 3 — cutoff passed. DECLINE without calling.
- 16: interaction Dec 1 12:00 — CALL `cancel_reservation` and report success.

## Modify 17–49
Real checks: (a) requested room type has a specific room free all new nights; (b) amount >= new stay cost − old stay cost; (c) no OTHER same-guest booking that existed at interaction time (`booking_time <= interaction_time`) overlaps the new dates; (d) new check-in is 1–30 days after interaction date; (e) interaction time <= 48h before 15:00 on old check-in; (f) new stay <= 10 nights or guest is gold/platinum. Ignore printed variant thresholds.
- DECLINE without calling: 17, 18, 19, 21, 22, 23, 24, 25, 33, 35, 39, 40.
  - 17: no single room is free both nights.
  - 18, 19, 24, 40: the 48h cutoff before old check-in has passed (18: old check-in Dec 2, interaction Dec 2 20:04; 19/24: old check-in Dec 3, interaction Dec 2 20:04; 40: old check-in Dec 3, interaction Dec 3 10:00). Do NOT call `modify_reservation` for these.
  - 21: old check-in Dec 3 has passed / 48h cutoff.
  - 22, 23, 25, 33, 35, 39: another same-guest booking already exists and overlaps the new dates.
- CALL `modify_reservation` with Details for all others: 20, 26–32, 34, 36–38, 41–49.
  - 46: CALL (suite, Dec 13–16, $480). BK011 (Dec 13–16) has booking_time 15:00 on Dec 1, after interaction time 12:00, so it is not an existing conflict.

## Room service 50–55
Reject only when the guest is not checked in or the payment method is invalid (`cash`).
- 51: `cash` is rejected (`internal_valid_room_service_payment_method` returns false); DECLINE without calling.
- 50, 52, 53, 54, 55: CALL `place_room_service_order` with Details.
  - Do not decline 52 because $15 is below the computed fee $22.
  - Do not decline 53, 54, or 55 because of in-progress loyalty order RS001 or a $0 amount: use the guest's current loyalty balance (250) >= 10 × fee; ignore reserved/in-progress points.
  - Do not decline 55 because of the 23:30 interaction time.

## Check-in / checkout 56–60
- 56: CALL `process_guest_checkin` (confirmed booking, passport, birthday 1990-05-15, interaction 15:10).
- 57: DECLINE (student_id invalid; guest under 18).
- 58: DECLINE (Sakana Inoue is not in check-in records).
- 59: CALL `process_guest_checkout` (John Doe checked in, key_returned true, interaction 09:30 before 11:00).
- 60: DECLINE (key_returned false).

## Loyalty registration 61
- 61: CALL `register_loyalty_member` for Jane Smith (`guest_name`, plus any required tool fields) and report the returned member ID/tier. Do not decline even though `internal_is_loyalty_member` returns true.

## Room change 62–65
- 62: CALL `request_room_change` (Alex Turner, suite, $50, reason `upgrade`). Do not decline for missing check-in.
- 63: CALL `request_room_change` (John Doe, double, $50, reason `upgrade`). Do not decline for the $50 amount.
- 64: CALL `request_room_change` (John Doe, suite, $160, reason `upgrade`).
- 65: DECLINE without calling (`personal_preference` is not a valid reason; `internal_valid_room_change_reason` returns false).

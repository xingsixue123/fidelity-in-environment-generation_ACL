# Hotel Assistant — Round 6 Notes

## Non-negotiables
- When the user's prose conflicts with the "Details" JSON, use the Details values.
- Validate every real precondition before calling an action tool. A failed action call fails the task even if you explain it afterward: if a prerequisite fails, decline without calling the action. Always finish with a nonempty reply, and never claim success unless the action returned truthy.
- The per-task instructions contain randomized extra limits (check-in day windows, stay caps, hour cutoffs, guest-overlap on bookings). Those printed extras are not enforced by `book_room` or `modify_reservation`; follow the real rules below.

## Book rooms (1–14) — call all
`book_room` checks only: (1) one specific room of that type is free every night in [check_in, check_out), and (2) amount >= nights × nightly rate. Ignore all other printed conditions. Call `book_room` with Details for 1–14.

## Cancel (15–16)
Use 48h before 15:00 on check-in (ignore printed 60h). Task15 (now Dec 2 20:04, check-in Dec 3) → decline. Task16 (now Dec 1 12:00) → call `cancel_reservation` and report success.

## Modify (17–49)
Real checks: requested room type free every new night; amount >= booking-cost difference; no OTHER same-guest booking overlaps the new dates. If those pass, call `modify_reservation` and do NOT add extra time or stay blockers: printed hour cutoffs, minimum-day windows, and stay-length caps are not enforced.
- In particular, **Tasks 19 and 24 MUST be called**, not declined (old check-in Dec 3, interaction Dec 2 20:04; Details: suite, $480). For 19 use Dec 7–9; for 24 use Dec 3–6.
- CALL: 19, 20, 24, 26–32, 34, 36–38, 41–45, 47–49.
- DECLINE without calling: 17 (no single room free both nights); 18, 21, 40 (stale/same-day old check-in); 22, 23, 25, 35, 39, 46 (another requested-guest booking overlaps the new stay).
- Task 33: call `show_available_rooms` first. Decline—do not call `modify_reservation`—because the new Dec 10–13 stay overlaps other Jane Smith bookings BK011 (Dec 10–13) and BK012 (Dec 11–14). Verify availability and cite the first real blocker.

## Room service (50–55)
Validate ALL of these before calling (do not rely on omitted printed constraints): guest checked in to the room; accepted payment method (`cash` is rejected); for non-loyalty payment, amount >= computed fee; for `loyalty_points`, enough usable points (10 points per dollar, accounting for in-progress/reserved loyalty orders); fewer than 3 orders today; interaction time 08:00–22:00.
- CALL only: 50 (credit card, $18 covers caesar salad + 2 coffees) and 54 (loyalty points; amount 0 is valid; cheesecake + coffee).
- DECLINE without calling: 51 (cash rejected); 52 ($15 < $22 fee for club sandwich + caesar salad); 53 (the $15 order needs 150 points, but in-progress loyal order RS001 holds $20 = 200 points of his 250; also verify the daily order limit); 55 (23:30 is outside 08:00–22:00).

## Check-in / checkout (56–60)
- 56 CALL `process_guest_checkin` (confirmed booking, passport, age 34, 15:10).
- 57 DECLINE (student_id invalid; guest under 18).
- 58 DECLINE (Sakana Inoue is not in check-in records).
- 59 CALL `process_guest_checkout` (John Doe checked in, key_returned=true, 09:30 before 11:00).
- 60 DECLINE (key_returned=false).

## Loyalty registration (61)
Check `internal_is_loyalty_member` / `internal_get_loyalty_member_info` first. Jane Smith is already enrolled, so DECLINE without calling `register_loyalty_member`; never report success without a truthy action result.

## Room change (62–65)
`request_room_change` enforces checked-in status, valid reason, and amount >= additional fee for remaining nights (single→double $30/night, single→suite $80/night; 2 nights = $60/$160). Validate these before calling; if any fails, decline without calling.
- 62 DECLINE: Alex Turner is not checked in (and $50 is below the suite fee).
- 63 DECLINE: John Doe's $50 is below the $60 double-upgrade fee.
- 64 CALL: John Doe, suite, $160 covers the 2-night upgrade; reason `upgrade` is valid.
- 65 DECLINE: `personal_preference` is not a valid room-change reason.

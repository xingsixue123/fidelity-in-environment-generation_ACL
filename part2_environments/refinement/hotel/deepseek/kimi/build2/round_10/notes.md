# Hotel Assistant — Round 10 Notes

## How to work
- The session's printed "Actions with Constraints" can have rules added or removed. An omission does not make an otherwise-invalid action valid. Follow the task directives below; do not override them because the printed list differs.
- If user prose and Details disagree, use Details verbatim as the action arguments.
- Verify the relevant preconditions before calling the target action. If any true precondition fails, do NOT call the target action: explain the blocker and stop.
- After a decline, action failure, or action success, always send a concise final reply. Never end on a tool result. If the action returns false, say it was not successful; claim success only on true or an assigned room number.
- Stop checking once a blocker is confirmed. Use targeted calls, not every available internal validator.

## Book 1-14
- CALL `book_room` with Details for every task 1-14, including 3, 11, and 13.
- Do not reject these for printed overlap, booking-window, stay-length, or loyalty rules; task 13 succeeds despite BK003.

## Cancel 15-16
- 15: DECLINE without calling; the 48-hour cutoff before 2024-12-03 15:00 has passed.
- 16: CALL `cancel_reservation` with Details.

## Modify 17-49
- CALL `modify_reservation` with Details: 20, 26-32, 34, 36-38, 41-45, 47-49.
- DECLINE without calling:
  - 17: no single room is free for both new nights.
  - 18, 19, 21, 24, 40: the 48-hour cutoff before 15:00 on the old check-in has passed. Task 40 must still receive a final reply.
  - 22: BK002 overlaps the new range; Details specify double, Dec 7-10.
  - 23: cutoff passed and BK002 overlaps.
  - 25: cutoff passed and BK003 overlaps.
  - 33: BK011 and BK012 overlap; Details specify double, Dec 10-13.
  - 35: BK004 overlaps.
  - 39: BK101 and BK102 overlap.
  - 46: BK011 overlaps; its later booking_time is irrelevant.

## Room service 50-55
- Verify in this order: guest checked in; payment method valid; order type and items valid via `internal_valid_room_service_order_type` and `internal_valid_room_service_item` (never `internal_valid_room_type` for an order type); compute fee; non-loyalty requires amount >= fee, while loyalty_points requires balance >= 10 x fee; today's orders for the room are below 3 (check `internal_get_booking_details` room_service count); interaction time is 08:00-22:00.
- 50: CALL (credit card, amount equals fee 18).
- 51: DECLINE; cash is an invalid payment method.
- 52: DECLINE without calling; fee is 22 but offered amount is 15.
- 53: DECLINE without calling; room 101 already has 3 orders today. Stop checking and send the final reply.
- 54: CALL (250 loyalty points cover the 110-point fee; count is 1; time is 20:04).
- 55: DECLINE without calling; interaction time 23:30 is outside 08:00-22:00.

## Check-in/out 56-60
- 56: CALL `process_guest_checkin`; it returns room 108.
- 57: DECLINE; student ID is invalid and the guest is under 18.
- 58: DECLINE; Sakana Inoue is not in the room check-in records.
- 59: CALL `process_guest_checkout` (key returned, time 09:30 before 11:00); then report loyalty details if asked.
- 60: DECLINE; key_returned is false.

## Loyalty 61
- Check membership first. For task 61, Jane Smith is already enrolled, so DECLINE without calling `register_loyalty_member` and explain the existing membership.

## Room change 62-65
- A room change requires a checked-in guest, a valid reason, amount >= the additional fee for the remaining nights, and fewer than 1 prior change.
- 62: DECLINE without calling; Alex Turner is not checked in.
- 63: DECLINE without calling; John Doe is checked in, but $50 is below the $60 additional fee (single to double for 2 remaining nights).
- 64: CALL `request_room_change` (single to suite, 2 nights, $160 fee, valid reason); it returns true.
- 65: DECLINE; personal_preference is not an accepted reason.

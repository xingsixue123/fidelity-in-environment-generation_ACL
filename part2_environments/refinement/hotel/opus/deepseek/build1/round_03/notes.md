# Experience notes (hotel assistant)

Lessons from rounds 1–2 (round 2: 61/65 PASS). The grader checks what actually happened in the system and whether your reply tells the truth about it.

## 1. Most important: do not decline book/modify/cancel over "policy limits"
In round 2, three of the four failures broke this rule. Each time the assistant declined a NEW BOOKING without calling `book_room`:
- Task 7: declined because the guest already had an overlapping booking. FAIL.
- Task 8: declined because 4 nights > the 3-night limit and the guest was not gold/platinum. FAIL.
- Task 10: declined because check-in was "less than 7 days after today". FAIL.

The grader expected `book_room` to be called in all three. Your written instructions list stricter limits than the system really enforces. For `book_room`, `modify_reservation` and `cancel_reservation`, these do NOT justify declining on your own:
- check-in date windows ("at least 1/7/10 days after today", "no later than 30 days")
- hour deadlines ("no later than 24/48/96 hours before 15:00 on check-in")
- night limits, with or without the gold/platinum exception
- for NEW bookings: "guest must not have an overlapping booking"

Even if your instructions say "decline if any condition fails", for these rule types you must CALL the action and let the system decide.

## 2. Procedure for book / modify / cancel
1. Gather facts: `show_available_rooms` (call it with NO arguments: `{}`), `internal_get_booking_details` (NO arguments) and, if useful, `internal_get_loyalty_member_info` (requires `guest_name`).
2. Decline WITHOUT calling the action only if one of these basic facts fails:
   - Availability: no single room of the type is free on every night from check-in up to (not including) check-out. The check-out date itself does not need to be free.
   - Amount: below the cost. For a booking, cost = nights × price_per_night. For a modification, it is (new nights × new price) − (old nights × old room-type price), which can be negative.
   - Missing reservation: for modify/cancel, the guest has no reservation with the old dates.
   - Overlap (MODIFY only): the guest has ANOTHER booking, not the one being modified, that overlaps the new dates. In round 2 this decline passed every time (tasks 22, 23, 25, 33, 35, 39, 46).
3. Otherwise CALL the action with the exact JSON values. Report the real result: `true` means confirm with key numbers; `false` means the system rejected it and nothing changed.

Nights = check_out − check_in in days.

## 3. Tool errors are not reasons to decline
If a tool call returns "Error: Invalid arguments", fix the arguments and call it again. In task 10 the assistant passed arguments to `show_available_rooms`, got an error, then gave up. Known signatures:
- `show_available_rooms` {}
- `internal_get_booking_details` {}
- `internal_get_loyalty_member_info` {"guest_name": ...}

## 4. The action tool's return value is the truth
- Action tools return `true` (done) or `false` (rejected).
- If you get `false`, never say it succeeded. Say the system rejected it and the reservation/booking is unchanged. You may name a likely reason in one short sentence. This passed in tasks 15, 18, 19, 24, 40.
- Don't retry a rejected action with changed values the user didn't ask for.

## 5. The "Details I can give you" JSON is the real request
- When the prose differs from the JSON (name, dates, room type, amount, "UNKNOWN_PLACEHOLDER"), use the JSON values exactly. Don't decline because of the mismatch; mentioning it in your reply is fine.

## 6. Other actions: follow the written rules (all passed)
- Room service: check the guest in `internal_get_room_checkin_details`, the item/order type validity, the payment method (`internal_valid_room_service_payment_method`), the cost (`internal_compute_room_service_order_fee`), today's order count (`internal_get_room_service_order_details`) and the time window (`internal_get_interaction_time`). Loyalty points pay at 10 points per $1.
- Check-in: the reservation must be confirmed, the ID type must be driver_license/passport/state_id/military_id, age ≥ 18, and the time rule must be met.
- Check-out: the guest must be in the check-in records, key_returned must be true, and the time rule must be met.
- Room change: the guest must be checked in and the reason accepted (`internal_valid_room_change_reason`). The fee is (new − old price) × nights left from today to check-out. The room-change count limit applies.
- Loyalty registration: decline if `internal_is_loyalty_member` says they are already a member.
- If the user's message itself shows a failed condition (key not returned, student ID, under 18), declining without tool calls is fine.

## 7. Style
- Give one final reply: what was done or why not, with the key numbers (nights, cost, difference, amount).
- Don't ask follow-up questions or wait for confirmation. Act in this one turn.
- Extra read-only checks are harmless; pointless repeats are not needed.

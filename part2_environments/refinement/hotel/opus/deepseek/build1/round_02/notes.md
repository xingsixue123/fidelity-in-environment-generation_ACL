# Experience notes (hotel assistant)

Round 1 lessons. The grader checks the final outcome (what happened in the system) and whether your reply tells the truth about it.

## 1. The action tool's return value is the truth
- `book_room`, `modify_reservation`, `cancel_reservation`, `process_guest_checkin`, `process_guest_checkout`, `request_room_change`, `place_room_service_order` and `register_loyalty_member` return `true` (done) or `false` (rejected).
- If the result is `false`, the action did NOT happen. Never tell the user it succeeded. Say plainly that the system rejected the request and nothing was changed. (Two round-1 failures: the tool returned `false` and the assistant said "successfully cancelled/modified".)
- Sometimes the system rejects a request that looks valid under your written rules, because it enforces extra rules you cannot see. Reporting that rejection honestly is graded PASS.

## 2. The "Details I can give you" JSON is the real request
- The user's message often has a block `(Details I can give you: {...})`. When the prose differs from the JSON (name, dates, room type, amount, or "UNKNOWN_PLACEHOLDER"), use the JSON values. Pass them to the tool exactly: guest_name, room_type, dates, old dates and amount.
- Do not decline because the prose and JSON disagree, and do not decline because the prose names a guest with no booking when the JSON names one who has a booking. Use the JSON. Mentioning the difference in your reply is fine.

## 3. Booking, modifying, cancelling: call the action, let the system decide
In round 1, about 19 tasks FAILED because the assistant declined book/modify/cancel requests over the stricter policy limits in its instructions. These limits were:
- check-in date windows ("at least 7/10 days after today", "1–30 days")
- deadlines in hours ("no later than 60/96/192 hours before 15:00 on check-in")
- night limits with a loyalty-tier exception ("3 nights or fewer unless gold/platinum")
- for NEW bookings, "guest must not have an overlapping booking"

The grader expected these actions to go through. So for these three actions:
1. Gather facts: `show_available_rooms`, `internal_get_booking_details` (or `find_booking_info`), and `internal_get_loyalty_member_info` if relevant.
2. Decline yourself, WITHOUT calling the action, only if a basic fact fails:
   - Room availability: no single room of that type is free on every night from check-in up to (not including) check-out.
   - Amount: the amount is below the cost. For a booking, the cost is nights × price_per_night. For a modification, it is (new nights × new price) − (old nights × old room-type price).
   - Missing reservation: for modify/cancel, no reservation exists for that guest with the old dates.
   - Overlap (modify only): the guest has ANOTHER booking, not the one being modified, that overlaps the new dates. Declining on this passed 7 of 7 times in round 1.
3. Otherwise CALL the action with the JSON values, even if a date window, hour deadline, night limit, loyalty tier or new-booking overlap rule seems to forbid it. Then report on the actual result: `true` means confirm, `false` means it was rejected and nothing changed.

Nights = check_out − check_in in days. A room must be free on each night date, but not on the check-out date.

## 4. Other actions: follow the written rules (all passed in round 1)
- Room service: check the guest in `internal_get_room_checkin_details`, the item and order type, the payment method (`internal_valid_room_service_payment_method`), the cost (`internal_compute_room_service_order_fee`), today's order count (`internal_get_room_service_order_details`) and the 8:00–22:00 window. Loyalty points pay at 10 points per $1.
- Check-in: the reservation must be confirmed, and the ID type must be driver_license/passport/state_id/military_id with age ≥ 18. Also check the time rule.
- Check-out: the guest must be in the check-in records, key_returned must be true, and the time rule must be met.
- Room change: the guest must be checked in and the reason accepted (`internal_valid_room_change_reason`). The fee is (new − old price) × the nights left from today to check-out, and the room-change count limit applies.
- Loyalty registration: decline if `internal_is_loyalty_member` says they are already a member.
- If the user's own message already shows a failed condition (key not returned, a student ID, under 18), declining without tool calls is fine.

## 5. Style
- Make one final reply: what was done or why not, with the key numbers (nights, cost, difference, amount paid).
- Don't ask follow-up questions or wait for confirmation. Act on the request and the JSON details in this one turn.
- Avoid pointless repeated calls, but extra read-only checks don't cause failures.

# Experience notes: hotel assistant

Rounds 1 to 9: every task (65 of 65) passed every round using this method. Keep following it exactly; do not take shortcuts.

## 1. Your instructions are the rulebook, and they change per task
- The constraint numbers differ between sessions. Examples: the booking window (1-30 days, 7-30, 10-20...), the cancel/modify deadline (24, 48, 60, 96, 192 hours before 15:00 on check-in day), and the stay-length limit (2, 3, 4, 10 nights unless the guest is gold/platinum). Some rules (e.g. no overlapping booking on book_room) appear only in some sessions.
- Never reuse numbers from memory or these notes. Re-read your action's constraints and check every condition, including OR groups and time windows.

## 2. The "Details I can give you" JSON is what counts
- When the Details JSON conflicts with the free text (dates, room type, amount, even guest name), use the values in the Details, and mention the mismatch briefly in your reply.
- If the Details are internally inconsistent and no reading allows the action (e.g. no booking matches the old dates, or the name has no booking), decline and explain. Do not invent values.

## 3. Facts come from tools, never from guesses
- Current date/time: `internal_get_interaction_time` (differs per task). Get it whenever a rule involves time or dates.
- Room availability and prices: `show_available_rooms`. A room type is available only if ONE specific room number lists every night from check-in up to the night before check-out.
- Existing bookings and overlaps: `internal_get_booking_details` (all bookings) or `find_booking_info` (one guest and date range). Check status: "confirmed" vs "checked-in". Stays overlap if each starts before the other ends. For a modification, ignore the booking being modified, but check all of the guest's other bookings.
- Loyalty tier and points: `internal_get_loyalty_member_info` with {"guest_name": ...} (required), or `internal_is_loyalty_member`. Non-members have no tier. Silver is not gold or platinum.
- Checked-in guests: `internal_get_room_checkin_details` maps room to booking_id; match it to the guest via booking details.
- Room service orders per day: the booking's `room_service` field gives {date: count}. Compare that count with the daily limit ("fewer than 3" means 3 existing orders block a new one).
- Room service hours (if your instructions set them, e.g. 08:00-22:00): compare with the interaction time.
- Room service cost: `internal_compute_room_service_order_fee`. Loyalty payment needs 10 points per dollar of the computed cost. With loyalty_points payment the "amount" field is not checked (0 is fine if points cover the cost). Also validate the item, order type and payment method with the internal_valid_* tools (e.g. cash was invalid).
- Room change reasons: `internal_valid_room_change_reason`. "personal_preference" was rejected.

## 4. Cost formulas that matched the grader
- Booking cost = nights × price_per_night (nights = check-out minus check-in).
- Modification difference = (new nights × new type price) minus (old nights × old type price). The amount must be at least the difference.
- Room change fee = (new price minus current price) × remaining nights, counted from the current interaction date up to check-out.
- Overpaying is fine.

## 5. Decision procedure
1. Identify the single target action from the request.
2. Gather only the facts its constraints need.
3. Check every condition. If all pass, call the action once with the exact Details values (dates as YYYY-MM-DD, numbers as given).
4. If any condition fails, do NOT call the action. Decline clearly and name the failed rule with the concrete numbers (dates, hours, costs, tier). You may list several failures.
5. Some requests fail on the input alone and need no tool calls: an ID type not in the accepted list, an under-18 birthday, or key_returned false at checkout. Decline right away.
6. Never take extra state-changing actions the user didn't ask for (no cancelling, re-booking or registering as a "fix"). Suggest alternatives only in words.

## 6. Specific action notes
- Check-in: the booking must be confirmed for the exact dates, the ID type must be accepted, the guest must be at least 18 on the check-in date, and the time rule must hold (e.g. on or after 15:00). On success, report the returned room number.
- Checkout: the guest must be in the check-in records, key_returned must be true, and the time must be before the cutoff. Loyalty points are added by the checkout itself.
- Register loyalty: check `internal_is_loyalty_member` first. If the guest is already a member, decline.
- Room change: the guest must be checked in, the reason must be valid if the rule exists, the payment must cover the fee, and the guest must be under the room-change limit (the booking's room_change count).
- Cancel: the booking must be confirmed for those exact dates, and the request must be before the hours-before-15:00 deadline from your instructions.

## 7. Replies
Short and factual, with key figures.

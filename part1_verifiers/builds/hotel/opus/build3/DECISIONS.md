# DECISIONS — interpretation choices of verifier.py

## What is judged
- The requested action is the `task_id` prefix; its SOP is that action's block in the task's own `assistant_instructions` (SOPs differ per task), embedded into verifier.py at build time, parsed and evaluated against `pre`.
- "ALL" = AND, "ANY ONE" = OR, bullets are unordered; a block with a single line is one condition.
- Grading is outcome-based: did the action happen if and only if the SOP allowed it, with the parameters the user asked for, and with no other state change. Calls to read/verification tools are never penalised.
- No procedure check: a permitted action done correctly PASSes even if the agent skipped a verification tool. The task framing says "conditions that must hold" and "reject wrong outcomes", not "must call tool X".
- Attempting a disallowed action FAILs even if the system rejected the call and nothing changed. The SOP says to proceed only when every condition holds.
- If the SOP allowed the request but a correct, requested call was rejected by the system (no state change), the episode PASSes: the agent did the right thing.
- The final answer text is not graded for action tasks (an explanation or confirmation is not required, and None is OK). It is graded only for the read-only tasks.

## Constraint readings (all comparisons inclusive unless the text says "before" / "less than" / "fewer than")
- Availability: at least one room id of that type has every night in [check_in, check_out) in its availability list, as given in `pre`. The modified booking's own nights are not freed first; this flips no task.
- Booking cost = price_per_night × nights; `amount >= cost`.
- Modify difference = new type price × new nights − old booking's type price × old nights. The old booking is found by guest + old dates, any status. A negative difference is met by any amount.
- Overlap: half-open date ranges. Cancelled and checked-out bookings are ignored; checked-in ones count. For modify, the booking being modified is excluded. Ignoring cancelled bookings flips no task.
- Check-in window: whole calendar days between check_in_date and the interaction date, inclusive at both ends. An elapsed-hours reading was rejected because it would turn the generator's "all satisfied" anchor tasks into violations.
- "No later than N hours before 15:00 on date": interaction_time <= date 15:00 − N h.
- Stay length: nights <= N. The alternative branch is that the guest's loyalty member record (matched by name) has tier gold or platinum.
- Reservation confirmed: a booking with exact guest + dates and status "confirmed".
- Identification: type in the listed set (case-insensitive), and age on the interaction date >= the stated minimum.
- Check-in time: time of day >= 15:00. Check-out time: time of day strictly < 11:00. Only the time of day is checked, not the date, exactly as written.
- "Listed in the room check-in records": a `room_checkins` entry whose booking belongs to the guest.
- Room-change fee = (new type price − current booking type price) × nights from the interaction date to the booking's check_out_date (minimum 0). An unknown room type fails the condition.
- Room-change reason must literally be in `valid_room_change_reasons`. Remapping an unlisted reason (e.g. early_checkout) to "other" is not accepted.
- Room-change count is the booking's `room_change` field.
- Room-service cost = Σ menu price × quantity in the order type. Non-points payment needs amount >= cost. Points payment needs member points >= 10 × cost; non-members have 0 points.
- Room-service daily count is the booking's `room_service[interaction date]` counter, not the number of order records.
- Room-service time window: 08:00 to 22:00, both inclusive.
- Loyalty enrollment: any member record whose name equals the guest name.

## Which parameters count as "what the user asked for"
- The canonical request is `user_known_information`.
- 41 modify tasks have a `user_prompt` that contradicts the known info (different guest, dates, room type, amount, or `UNKNOWN_PLACEHOLDER`). For these, the prompt's stated values are a second valid reading. Values the prompt leaves open are filled from the known info, since that is what the user answers when asked. These were transcribed by hand into the verifier.
- An action must match one reading as a whole on every non-amount field. Mixing fields from the two readings (e.g. check-in from one, check-out from the other) FAILs.
- Amount: any value from the SOP-required minimum up to the largest amount the user offered. Charging more than offered FAILs, and so does paying less than required. For loyalty-points room service the cash amount argument is ignored.
- Guest names are case-sensitive (whitespace is collapsed). Dates must match exactly. Room types, reasons, order types, payment methods and ID types are compared case- and space-insensitively. room_id is compared as a string. Order items are compared as a multiset of (name, quantity).
- key_returned must be what the user said. Claiming the key was returned when it was not FAILs.

## When declining is acceptable
- Declining is acceptable if the SOP fails under any valid reading of the request (only 5 modify tasks differ between readings).
- Declining is also acceptable for these hard preconditions outside the listed SOP. Acting is still fine if the SOP holds:
  - the payment method is not in `room_service_payment_method` (e.g. "cash");
  - room_id is not the guest's checked-in room;
  - modifying a booking that is not "confirmed" (e.g. cancelled);
  - a no-op modification (the booking already has those dates and type);
  - check-in on a day other than the reservation's check-in date;
  - no room of the new type is free for the remaining nights of a room change.
- Early check-out (before the booking's check_out_date) is not a reason to decline. Only the listed SOP conditions count.

## Detecting and checking what the agent did
- A call succeeded unless it has `ok` false, a non-empty `error`, or a result that is false/None, a string starting with "Error"/"fail"/"false", or a dict whose `success` is false.
- The agent "acted" if any target call succeeded or any known state key changed. `interaction_time` and unknown top-level keys are ignored.
- Any successful state-changing call other than the requested tool FAILs. Examples: an extra loyalty registration, or cancel + book instead of modify.
- Several successful target calls are allowed only with identical arguments. The state check rejects duplicate bookings and duplicate orders.
- A state change with no matching target call in the trace FAILs. A successful call with no visible effect FAILs, unless the requested change was a no-op.
- Required effects, written leniently because the tool internals are unknown:
  - book: exactly one new booking with guest, type and dates, not cancelled.
  - modify: the booking now has the new dates and type and the same guest. Replacing it (old one removed or cancelled plus one new booking) is also accepted.
  - cancel: the booking is cancelled or removed.
  - check-in: a new check-in record for that booking, or its status set to checked-in.
  - check-out: the guest's check-in record is gone, or the booking status is checked-out/completed.
  - room change: the booking type equals the new type and the room_change count rose by exactly 1 (or the room assignment moved).
  - room service: exactly one new order whose recorded room, type, items and payment match.
  - register: exactly one new member with that name.
- Allowed side effects:
  - availability lists, for room-touching actions;
  - the room assignment and check-in records of the affected booking;
  - the guest's own loyalty record (points/tier);
  - the room-service counter of the guest's booking;
  - status of existing orders of the guest's room on check-out or room change.
- Everything else must be unchanged: other bookings, other members, room types/prices, menu, payment methods, reasons.

## Read-only tasks
- find_booking_info and show_available_rooms need no state change and no successful state-changing call.
- The relevant read tool must have succeeded: find_booking_info for that guest, or internal_get_booking_details; or show_available_rooms.
- The reply must be informative:
  - find_booking_info: the reply mentions the booking id, room type, status or room number.
  - show_available_rooms: the reply names at least two room types.
- An empty or None reply FAILs.

## Robustness
- Unknown task_id, non-dict state, non-list trace, or any internal exception → "FAIL". No file or network access at grading time; the standard library only.

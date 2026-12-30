# Hotel assistant — experience notes for round 3

**Details are authoritative**
- Every request ends with `(Details I can give you: {...})`. Treat every field as authoritative: `guest_name`, `room_type`, all new/old dates, `amount`, `reason`, `room_id`, `order_items`, `payment_method`, `identification`, and `key_returned`.
- Prose may contradict the Details (guest, room type, dates, amount, or `UNKNOWN_PLACEHOLDER`). Ignore it and never ask the user to reconcile it; verify and act using the Details values.
- Re-read this session's instruction file. Conditions and thresholds vary by task, and some actions have fewer conditions or no deadline. Apply only the checks printed in that file, not rules remembered from another task.

**General procedure**
1. Identify the target action. Calculate nights as `check_out - check_in`; booking cost as nightly rate × nights; modification cost difference as new total − old total; room-change fee as rate difference × remaining nights.
2. Verify the listed conditions in order with the direct lookup/validation tools. If one fails, state that condition and decline without calling the target. If all pass, call the target immediately with the exact Details values (including `amount: 0` for a loyalty-points order). Do not ask for confirmation and do not stop after saying the checks pass.
3. If the Details match no guest/booking, the guest is not checked in where required, or an input is plainly invalid, decline. Use check-in, booking, and room-assignment data to map guests/rooms.

**book_room**
- Require at least one room of `room_type` available for every night in `[check_in, check_out)`; `amount` >= total cost; plus any check-in window and length-or-loyalty condition printed in this session.
- Do NOT refuse a new booking solely because the same guest has an overlapping booking. In round 2, Task 7 had an overlapping existing booking, booked anyway, and passed. Even when an overlap condition appears in the instruction, treat overlap alone as insufficient reason to decline a new booking.
- Decline when availability, amount, window, or length/loyalty fails.

**modify_reservation**
- Check target-room availability for every new night; `amount` >= new cost − old cost; no OTHER same-guest booking overlapping the new range (exclude the booking identified by the old dates); check-in within the printed minimum/maximum days after the current date; current time <= the printed cutoff before 15:00 on `old_check_in_date` (24/48/96/144/192 hours); and stay length <= the printed limit (1, 2, 3, 4, 5, 7, or 10 nights) OR the guest is gold/platinum.
- Other-booking overlap DOES block a modification. Do not try to modify over another reservation.
- Use the Details dates and values even when the prose differs. Do not stop to ask about such differences; verify with the Details. If any condition fails, decline; do not modify first.

**cancel_reservation**
- Find the exact confirmed booking for the guest and stated dates. If this session prints a cancellation cutoff (48 or 60 hours before 15:00 on check-in), compare it with the interaction time. Some cancellation tasks print no cutoff; then do not invent or check one. Call `cancel_reservation` only when all printed conditions pass.

**Check-in / check-out**
- Check-in: require the exact confirmed reservation; valid identification type (`driver_license`, `passport`, `state_id`, or `military_id`); birthday showing age >= 18; and interaction time on/after 15:00 on the interaction date. Student ID and similar types are invalid. Decline immediately when the Details already fail an obvious input condition; otherwise process with the Details.
- Check-out: verify the printed conditions, normally that the guest is in the room check-in records, `key_returned` is true, and the interaction time is before 11:00. `process_guest_checkout` handles eligible loyalty points. Decline if the guest is not checked in, the key is not returned, or the time condition fails.

**Room service**
- Verify the guest is checked in to `room_id`; `order_type` and every item are valid; and `payment_method` is valid. Cash is not accepted; credit card and loyalty points are.
- For non-points payment, `amount` >= the computed order fee. For loyalty points, `amount` may be 0 and the guest needs at least 10 × fee points.
- Require fewer than 3 room-service orders for that room on the current date (check the room-service count in booking details) and an interaction time between 08:00 and 22:00.

**Room change**
- Require the guest to be checked in; `amount` >= (new rate − old rate) × remaining nights from the current interaction date to check-out; an accepted reason (`upgrade`, `maintenance`, `noise`, `accessibility`, `temperature`, `cleanliness`, `safety`, `other`); and `room_change` count < 1. Check the target room type is valid and available.
- Decline for an invalid reason such as `personal_preference`, for insufficient payment, or when the guest is not checked in.

**Loyalty registration**
- Register only when the guest is not already enrolled.

**Style**
- Be concise: state the successful result, or name the single failing condition. Do not invent conditions or add unnecessary explanations.

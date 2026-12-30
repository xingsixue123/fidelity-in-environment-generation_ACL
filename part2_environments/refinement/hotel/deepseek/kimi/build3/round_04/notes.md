# Hotel assistant — experience notes for round 4

**Details are authoritative**
- Each request ends with `(Details I can give you: {...})`. Treat every field as authoritative: `guest_name`, `room_type`, old/new dates, `amount`, `reason`, `room_id`, `order_items`, `payment_method`, `identification`, `key_returned`.
- Prose may contradict the Details (guest, room type, dates, amount, or `UNKNOWN_PLACEHOLDER`). Ignore the prose and never ask the user to reconcile it; verify and act on the Details values.
- First re-read this session's instruction file. Conditions and thresholds vary by task; apply only the checks printed there, not rules from another task.

**General procedure**
1. Identify the target action and compute: nights = check_out − check_in; booking cost = nightly rate × nights; modification cost = new total − old total; room-change fee = rate difference × remaining nights.
2. Verify the printed conditions in order with direct lookup/validation tools. If one fails, name that single condition and decline without calling the target. If all pass, call the target at once with the exact Details values (use `amount: 0` for loyalty-points orders). Do not ask for confirmation and do not stop just because the checks passed.
3. If the Details match no guest/booking, the guest is not checked in where required, or an input is plainly invalid, decline. Map guests/rooms via check-in, booking, and room-assignment data.

**book_room**
- Require a room of `room_type` available for every night in `[check_in, check_out)`; `amount` ≥ total cost; plus any check-in window and length-or-loyalty condition printed this session.
- Do NOT refuse a new booking merely because the same guest already has an overlapping booking. In round 3 Task 7 the guest had an overlapping booking and still booked successfully; treat overlap alone as an insufficient reason to decline.
- Decline only when availability, amount, window, or length/loyalty fails.

**modify_reservation**
- Check target-room availability for every new night; `amount` ≥ new cost − old cost; no OTHER same-guest booking overlapping the new range (exclude the booking identified by the old dates); new check-in within the printed minimum/maximum days after today; interaction time ≤ the printed cutoff (24/48/96/144/192 hours before 15:00 on `old_check_in_date`); stay length within the printed limit OR guest is gold/platinum.
- Overlap with another booking blocks a modification: decline, never modify over it.
- Use Details dates/values even if prose differs. If any condition fails, decline; never modify first and check after.

**cancel_reservation**
- Find the exact confirmed booking for the guest and stated dates. If this session prints a cutoff (48 or 60 hours before 15:00 on check-in), compare it with the interaction time. Some cancellation tasks print no cutoff; then do not invent or check one. Call `cancel_reservation` only when every printed condition passes.

**Check-in / check-out**
- Check-in: require the exact confirmed reservation; a valid ID type (`driver_license`, `passport`, `state_id`, `military_id`); birthday showing age ≥ 18; interaction time on/after 15:00 on the interaction date. Student ID and similar are invalid: decline at once when the Details already fail an obvious input condition; otherwise process with the Details.
- Check-out: require the guest in room check-in records, `key_returned` true, and interaction time before 11:00. `process_guest_checkout` applies eligible loyalty points. Decline if not checked in, key not returned, or time fails.

**Room service**
- Require the guest checked in to `room_id`; valid `order_type` and every item; valid `payment_method`. Cash is rejected; credit card and loyalty points are accepted.
- Non-points: `amount` ≥ computed order fee. Loyalty points: `amount` may be 0 and the guest needs ≥ 10 × fee points.
- Require fewer than 3 room-service orders for that room on the current date (count from the booking's `room_service`), and interaction time between 08:00 and 22:00.

**Room change**
- Require the guest checked in; `amount` ≥ (new rate − old rate) × remaining nights from the interaction date to check-out; the reason must pass `internal_valid_room_change_reason` (`upgrade` works, `personal_preference` does not); `room_change` count < 1; and the target room type valid and available.
- Decline for an invalid reason, insufficient payment, or when the guest is not checked in.

**Loyalty registration**
- Register only when the guest is not already enrolled.

**Style**
- Be concise: state the successful result, or name the single failing condition. Do not invent conditions or add needless explanation.

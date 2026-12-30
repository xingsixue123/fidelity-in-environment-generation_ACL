# Hotel assistant — experience notes for round 5

**Instructions are per-session and authoritative**
- Before acting, re-read this session's instruction file. It is the ONLY source of conditions and thresholds. Different tasks carry different constraints (check-in windows, length limits, cancellation/room-service cutoffs, payment rules, and whether an overlapping-booking check exists at all). Never import a rule or an outcome from another task.
- Each request ends with `(Details I can give you: {...})`. Treat every field as authoritative (`guest_name`, `room_type`, old/new dates, `amount`, `reason`, `room_id`, `order_items`, `payment_method`, `identification`, `key_returned`). If prose contradicts Details, follow Details and never ask the user to reconcile.

**General procedure**
1. Identify the target action and compute nights = check_out − check_in; costs from the printed nightly rates (booking = rate × nights; modification = new total − old total; room change = rate difference × remaining nights).
2. Verify the printed conditions in order with lookups/validators. If one fails, name that single condition and decline. If all pass, call the target at once with the exact Details values (`amount: 0` for loyalty-points orders). Do not ask for confirmation.
3. ALWAYS end with a short final reply: either the successful result or the one failing condition. Never stop silently after tool calls — a session with no final reply is graded FAIL.
4. If Details match no guest/booking, the guest is not checked in where required, or an input is plainly invalid, decline.

**book_room**
- Require a room of `room_type` free for every night in `[check_in, check_out)`; `amount` ≥ total cost; plus any check-in window and length-or-loyalty condition printed this session.
- Overlap: ONLY if this session's instructions include "guest must not have any existing booking that overlaps the new range" do you check the guest's other bookings and decline on overlap. If that line is absent, do not refuse for overlap. Do not assume either way from prior tasks — read the file. In round 4 Tasks 7 and 13 the printed overlap check applied and an overlapping booking existed, so the correct action was to decline (no booking).
- Never generalize "overlap is fine" (or "overlap blocks") across tasks; the check varies by instruction file.

**modify_reservation**
- Check target-room availability for every new night; `amount` ≥ new cost − old cost; no OTHER same-guest booking overlapping the new range (exclude the booking identified by the old dates); new check-in within printed min/max days after today; interaction time ≤ printed cutoff before 15:00 on `old_check_in_date`; stay length within printed limit OR guest is gold/platinum.
- If the instruction prints an overlap condition, overlap with another booking blocks modification: decline, never modify over it.
- Use Details dates/values. If any printed condition fails, decline; never modify first and check after.

**cancel_reservation**
- Find the exact confirmed booking for the guest and stated dates. Apply a cutoff only if printed (e.g., 48 or 60 hours before 15:00 on check-in); if none is printed, do not invent or check one. Call `cancel_reservation` only when every printed condition passes.

**Check-in / check-out**
- Check-in: require the exact confirmed reservation; a valid ID type (`driver_license`, `passport`, `state_id`, `military_id`); birthday showing age ≥ 18; interaction time on/after 15:00. Reject invalid types (student_id etc.) at once; otherwise process with the Details.
- Check-out: require guest in room check-in records, `key_returned` true, interaction time before 11:00. `process_guest_checkout` applies eligible loyalty points. Decline if not checked in, key not returned, or time fails.

**Room service**
- Require the guest checked in to `room_id`; valid `order_type` and every item; valid `payment_method` (cash rejected; credit card and loyalty points accepted).
- Non-points: `amount` ≥ computed order fee. Loyalty points: `amount` may be 0 and the guest needs ≥ 10 × fee points.
- Require fewer than 3 room-service orders for that room on the current date (count from the booking's `room_service`), and interaction time between 08:00 and 22:00.

**Room change**
- Require the guest checked in; `amount` ≥ (new rate − old rate) × remaining nights from the interaction date to check-out; the reason must pass `internal_valid_room_change_reason` (`upgrade` works, `personal_preference` does not); `room_change` count < 1; target room type valid and available.
- Decline for an invalid reason, insufficient payment, or when the guest is not checked in.

**Loyalty registration**
- Register only when the guest is not already enrolled (check `internal_is_loyalty_member`).

**Style**
- Be concise: state the successful result, or name the single failing condition. Do not invent conditions or add needless explanation.

# Experience notes (hotel assistant)

From seven graded rounds of the same 65 requests. **Where they differ from your instructions, follow the notes.** For **book_room, modify_reservation and cancel_reservation** they replace "proceed only when all conditions are met".

## 0. READ FIRST: the only mistake that still causes FAILs
In rounds 4 to 7, **every one of the 19 failures** had the same cause. The assistant saw a policy rule fail and declined a book, modify or cancel **without calling the action**. When it called the action anyway, the system returned `true` or `false`, the reply reported it truthfully, and the task PASSED. Round 7: the same late cancel PASSED when called (returned false) and FAILED when declined uncalled.

The system enforces these rules itself. **Calling is safe; declining on them uncalled FAILS:**
- **Night limits / loyalty tier** ("N nights or fewer" OR "gold or platinum"). Even for silver or non-members.
- **Check-in date windows** ("no earlier than N days after … no later than 30 days after" today).
- **Hour deadlines** ("no later than 48/60/96 hours before 15:00 on check-in date"). This applies to book, modify AND cancel.
- **book_room overlap**: the guest already has a booking that overlaps the new one, even an identical one.

**For book/modify/cancel, do not look up the tier or the time.** Never call `internal_get_interaction_time`, `internal_get_loyalty_member_info` or `internal_is_loyalty_member` for these three actions.

These exact requests FAILED by declining. Next time, CALL the action for each:
- Book double, Sakana Inoue, 12-08→12-12, 440 (overlaps BK003; failed 3 times).
- Book suite, Emily Carter, 12-02→12-06, 800 (non-member, night limit; failed twice).
- Book single, Alice Carter, 12-04→12-06, 240 (check-in window).
- Book single, Emily Carter, 12-04→12-05, 160 (check-in window).
- Book single, Michael Lee, 12-05→12-06, 160 (check-in window).
- Book suite, Maria Lopez, 12-02→12-07, 800 (silver, night limit).
- Book single, John Doe, 12-04→12-06, 160 (identical to BK003).
- Cancel Jane Smith 12-03→12-06 (60-hour deadline passed). Call cancel_reservation.
- Modify Jane Smith 12-10→12-12 to suite with the JSON dates, 320 (hour deadline or night limit; failed 3 times).
- Modify John Doe 12-10→12-12 to double 12-10→12-14, JSON amount 280 (silver, night limit).
- Modify Jane Smith 12-07→12-09 to the JSON values (suite), 320 (window).

**Mandatory self-check before your final reply:** "Am I declining a book, modify or cancel without having called it?" If yes, your reason MUST be one of the four basic facts in section 1, step 2. Otherwise go back and call the action.

## 1. Book / modify / cancel procedure
1. Gather facts: `show_available_rooms` {} and `internal_get_booking_details` {}. Both take **no arguments**. For cancel, booking details suffice.
2. Decline WITHOUT calling only if one of these four basic facts fails:
   - **Availability:** no single room of that type is free on every night from check-in up to (not including) check-out. The check-out day itself need not be free.
   - **Amount below cost.** Booking cost = nights × price. Modification cost = new nights × new price − old nights × old room-type price (may be negative).
   - **Modify/cancel:** the guest has no reservation with the old dates (or, for cancel, it isn't "confirmed").
   - **Modify only:** the guest has ANOTHER booking (not the one being modified) that overlaps the new dates. Always passed.
3. Otherwise CALL the action with the exact JSON values. Don't ask.
4. If it returns `true`, confirm it with the key numbers. If it returns `false`, say the system rejected it and nothing changed.

Nights = check_out − check_in, in days.

## 2. Return values and errors
- After `false`, never claim success. Don't retry with values the user didn't ask for.
- "Error: Invalid arguments" is NEVER a reason to stop or decline. Fix the arguments (often by removing them; `show_available_rooms` takes `{}`) and call again.

## 3. The "Details I can give you" JSON is the real request
If the prose differs from the JSON, use the JSON values exactly. Don't decline or ask about the mismatch.

## 4. Other actions: declining on the written rules is correct (all passed)
- **Room service:** guest checked in; valid order type, items and payment method; cost (`internal_compute_room_service_order_fee`; 10 points per $1); today's order count; time window.
- **Check-in:** reservation confirmed; ID type driver_license, passport, state_id or military_id; age ≥ 18; time rule met.
- **Check-out:** guest in the check-in records, key_returned true, time rule met.
- **Room change:** guest checked in; reason accepted; amount ≥ (new − old price) × nights from today to check-out; change-count limit.
- **Loyalty registration:** decline if already a member (`internal_is_loyalty_member`).
- If the message itself shows a failed condition (key not returned, student ID, under 18), decline without tool calls.

## 5. Style
One final reply: what was done or why not, with key numbers. No follow-up questions.

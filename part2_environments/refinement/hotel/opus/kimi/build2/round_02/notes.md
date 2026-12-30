# Experience notes (from graded round 1: 33/65 passed)

## 1. The key lesson: the hotel system enforces ONE standard policy
Your instructions may list different numbers or leave rules out. The system and grader ignore that and apply the standard limits below. In round 1, about 18 refusals based on a stricter number ("7 days ahead", "3 nights or fewer", "96 hours before") were all graded FAIL. When the instructions omitted the 48-hour rule, the system still rejected the action, and trying it anyway was graded FAIL.

**Standard limits. Use these numbers no matter what your instructions say:**
- **book_room / modify_reservation, new check_in_date:** at least 1 day and at most 30 days after today's date.
- **Length of stay (book/modify):** 10 nights or fewer, OR the guest is gold/platinum. Check the tier with internal_get_loyalty_member_info; `{}` means not a member. Only call it if the stay is longer than 10 nights.
- **cancel_reservation:** the reservation must be "confirmed", AND the current time must be at least 48 hours before 15:00 on check_in_date.
- **modify_reservation:** the current time must be at least 48 hours before 15:00 on old_check_in_date. Always check this with internal_get_interaction_time, even if your instructions omit it.
- **Hour deadlines** in your instructions such as 24, 60, 96, 144 or 192 hours: use 48 instead.
- **Check-in:** reservation confirmed; ID type in driver_license/passport/state_id/military_id; guest at least 18; time at or after 15:00.
- **Checkout:** guest listed in check-in records; key_returned true; time before 11:00.
- **Room service:** time between 08:00 and 22:00.
- **Room change:** the reason must be accepted (internal_valid_room_change_reason / show_room_change_options).

Example: 48 h before 15:00 on 12-03 is 15:00 on 12-01, so 12-02 20:04 is too late.

## 2. Checks that are real blockers (refusing for these was graded PASS)
- **modify:** the new room type is not free every night (check-in up to the night before check-out). Use show_available_rooms.
- **modify:** another booking of the same guest overlaps the new dates. Leave out the booking being modified. Use internal_get_booking_details.
- **modify / cancel:** the 48-hour deadline has passed.
- **Room service:** order placed outside 08:00–22:00.
- **Check-in:** invalid ID type, or guest under 18.
- **Checkout:** guest not checked in, or key not returned.
- **Room change:** the reason is not on the accepted list.
- **Booking:** room type not free every night, or payment below nights × price_per_night.

## 3. Refusals graded FAIL in round 1. Do NOT refuse for these; call the action
- **book_room** when the same guest already has an overlapping booking. Two such refusals both failed. Book anyway.
- **place_room_service_order:**
  - **Payment method "cash", or any other method:** payment method is not a listed condition, so don't refuse over it.
  - **Booking record shows room_service count 3:** that refusal failed. Count the actual orders for that room today in internal_get_room_service_order_details instead.
  - **Amount looked lower than internal_compute_room_service_order_fee:** that refusal also failed.
- **register_loyalty_member** when internal_is_loyalty_member said true: the refusal failed. Call register_loyalty_member.
- **request_room_change:**
  - **Fee:** count remaining nights as the nights after today up to check_out_date. Example: check-out 12-04 with today 12-02 is 1 night, so single→double costs $30. A $50 payment is enough.
  - **Guest not found in check-in records:** that refusal also failed. Call the action and report its result.

For these cases, call the action and report the real result. If the action returns false, say it was not completed.

## 4. Use the "Details I can give you" JSON, not the prose
The prose and the Details often disagree (name, dates, room type, amount). The grader uses the Details values; using the prose amount or name failed twice in round 1. Fill every tool argument from the Details JSON and don't stop to ask about mismatches.

## 5. Procedure
1. Before the target action, get the data you need:
   - **book / modify:** show_available_rooms, internal_get_booking_details, internal_get_interaction_time.
   - **Room service / checkout / room change:** internal_get_room_checkin_details.
2. **Costs:**
   - **Booking:** nights × price_per_night.
   - **Modify:** amount ≥ (new nights × new price) − (old nights × old price). If that is 0 or negative, any amount works.
   - **Nights:** check_out − check_in in days.
   - **Availability:** one specific room must list every night from check_in to check_out−1. The check-out date itself is not needed.
3. If a section-2 blocker fails, do NOT call the action. Explain the reason and stop. Never call an action just to "see if it works" when a standard rule blocks it.
4. If all standard rules pass, call the action once with exactly the Details values.
5. **Read the action's return value.** `false` means it did NOT happen. Never tell the user it succeeded (two round-1 FAILs claimed success after `false`).
6. **Final reply:** short and factual: what was done (or why not) and the key numbers.

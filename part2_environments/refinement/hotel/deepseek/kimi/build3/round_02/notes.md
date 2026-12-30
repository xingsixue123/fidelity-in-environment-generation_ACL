# Hotel assistant — experience notes for round 2

**The Details block is authoritative**
- Each request ends with "(Details I can give you: {...})". Treat that JSON as the true arguments: guest_name, room_type, check_in_date, check_out_date, old_check_in_date, old_check_out_date, amount, reason, room_id, order items, payment_method, identification, key_returned.
- The prose sentence often contradicts the Details (different dates, room type, or amount). Ignore the prose on conflicts. Do NOT ask the user to clarify or "confirm" a conflict; verify and act (or decline) using the Details values.
- Only apply the conditions printed in THIS session's instruction file. They differ per task: the allowed check-in window (0/1/2/3/7/10 days), the time cut-off (24/48/96/192 hours), and the stay-length limit (2/3/4/5/10 nights) all change. Never reuse a rule from memory or another task.

**Decision procedure**
1. Fetch only the facts needed, using the Details values; typical tools are internal_get_interaction_time, show_available_rooms, internal_get_booking_details, internal_get_loyalty_member_info, and internal_valid_* .
2. Evaluate each listed condition in order. Cost = price_per_night × number of nights (check_out − check_in). Cost difference = new cost − original cost.
3. If every condition passes, call the target action with the exact Details values and report success. Do not stop after "everything checks out" and do not ask for confirmation.
4. If any condition fails, name that condition and decline; do not call the action.
5. If the Details point to a guest or reservation that does not exist (no matching old dates/guest) or are internally impossible, decline/inform. Asking in that case is acceptable.

**book_room**
- Check: a room is available for every night in [check_in, check_out); amount ≥ total cost; any check-in window in this task; the length-of-stay-or-loyalty rule in this task.
- A same-guest booking that overlaps the requested dates is NOT, by itself, grounds to refuse. In round 1 two refusals based only on such overlap were FAILs; the expected outcome was to book. If overlap is the only concern and all other conditions pass, call book_room and report the result.
- Still decline when availability, amount, date window, or length/loyalty genuinely fails.

**modify_reservation**
- Check: room available every new night; amount ≥ new cost − old cost; the guest's OTHER bookings must not overlap the new range (exclude only the old range named in old_check_in/old_check_out); the check-in window; the time cut-off; the length-or-loyalty rule.
- The overlap rule DOES block modifications: several round-1 declines based on another overlapping booking were correct. Do not book a modification over another reservation.
- Round-1 failures: three requests had valid Details but the assistant stopped to ask about prose-vs-Details differences; the correct action was to verify and modify with the Details values. In one case the Details gave a new check-in earlier than that task's window (10 days after the current date), so the correct answer was to decline using the Details dates, not the prose dates.

**cancel_reservation**
- Cancel only if the reservation is confirmed and the current time is no later than this task's stated hours before 15:00 on check-in (values vary, e.g. 48 or 60 hours).

**Check-in / check-out**
- Check-in: confirmed reservation; identification type in [driver_license, passport, state_id, military_id]; birthday implies age ≥ 18; time on/after 15:00. Student IDs and similar are invalid → decline.
- Check-out: guest is in the room check-in records; key_returned = true when the task lists that condition; time before 11:00.

**Room service**
- Guest checked in; order_type and every item valid; payment_method valid (cash is not accepted; credit card and loyalty_points are); if not loyalty_points, amount ≥ order cost; if loyalty_points, balance ≥ 10 × cost; fewer than 3 orders for that room today; time between 8:00 and 22:00.

**Room change**
- Guest checked in; amount ≥ fee (room-rate difference × remaining nights); reason from the accepted list (upgrade, maintenance, noise, accessibility, temperature, cleanliness, safety, other); room_change count < 1.

**Loyalty registration**
- Register only if the guest is not already enrolled.

**Style**
- Be concise: state the outcome; when declining, state the single failing condition. Do not invent extra rules or over-explain.

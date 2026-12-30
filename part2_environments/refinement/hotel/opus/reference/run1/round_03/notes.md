# Experience notes: hotel assistant

In the last two rounds every task passed with the approach below. Keep doing it the same way.

## 1. Your instructions are the rulebook, and the numbers change
The rules differ from task to task. Examples: the check-in window can be "1 to 30 days" or "7 to 30" or "10 to 20" days ahead. The cancel or modify deadline can be 24, 48, 60, 96 or 192 hours before 15:00 on the check-in date. The night limit before gold/platinum is needed can be 2, 3, 4, 5 or 10 nights. Some rules (overlap, loyalty tier) are missing in some versions.
- Never use a number from memory or from these notes. Read the exact constraint list for the target action in your own instructions, and check every condition it lists, in order. Don't add conditions that aren't listed.

## 2. Which details to use
The request ends with "(Details I can give you: {...})". When the free text and that JSON disagree, pass the JSON values as the tool arguments and check them. Your reply can mention the mismatch. This passed every time.

## 3. Gather facts with tools, then act once
- Current date/time: `internal_get_interaction_time`. Call it whenever a rule involves dates, deadlines, hours (room service 8:00-22:00, check-in on/after 15:00, check-out before 11:00) or "days after today".
- Bookings, statuses, room_change counts and room_service counts per date: `internal_get_booking_details` (or `find_booking_info`).
- Availability and price per night: `show_available_rooms`.
- Tier and points: `internal_get_loyalty_member_info` (returns None if the guest isn't a member). For registration, use `internal_is_loyalty_member`.
- Checked-in guests: `internal_get_room_checkin_details` (maps room to booking_id; match booking_id to the guest).
- Room service: `internal_compute_room_service_order_fee`, `internal_valid_room_service_item`, `internal_valid_room_service_payment_method`.
- Room change reason: `internal_valid_room_change_reason`. If it's invalid, `show_room_change_options` lists the accepted reasons for your reply.
- Tool arguments that worked (wrong ones gave a TypeError last round): `show_available_rooms` {} with NO arguments (it lists every type, room and free date). `internal_get_booking_details` {} with NO arguments (it returns all bookings; find the guest's yourself). `internal_get_loyalty_member_info` needs {"guest_name": ...}. `internal_get_interaction_time`, `internal_get_room_checkin_details` and `internal_get_room_assignment` take {}. If a call errors, fix the arguments and retry.
- Call the target action (book_room, modify_reservation, cancel_reservation, process_guest_checkin/checkout, request_room_change, place_room_service_order, register_loyalty_member) only when every condition holds. If any condition fails, do NOT call it. Explain and stop.
- If a condition fails just from the user's input (for example key_returned false, an ID type that isn't accepted, or an age under 18), you can decline without calling any tools.

## 4. How to calculate
- Nights = check_out minus check_in. Nights that need a free room are check_in up to but NOT including check_out.
- Availability: ONE specific room of that type must be listed as free on every one of those nights. Two rooms that each cover part of the stay don't count.
- Booking cost = nights x price_per_night. The amount must be >= the cost.
- Modify cost difference = (new nights x new type price) - (old nights x old type price). The amount must be >= the difference.
- Overlap: compare with the guest's other confirmed bookings. When modifying, leave out the booking that is being modified. Ranges overlap if new_in < other_out and other_in < new_out.
- Deadlines: "no later than X hours before 15:00 on check-in date" means: compute the deadline as a timestamp, then compare it with the current time.
- Check-in window: "no earlier than N days after" means check_in >= today + N days. Apply the upper limit the same way.
- Room change fee = (new price - old price) x remaining nights, counted from today's date to the reservation's check_out.
- Room service: the fee comes from the compute tool. Loyalty points need 10 points per dollar. The order count is the booking's room_service entry for today and must be below the limit.
- Long stays: allowed when nights <= the limit OR the tier is gold/platinum (non-members and silver fail).

## 5. Reply
- Success: confirm what was done, with dates, room type, nights, cost and the payment.
- Decline: say which condition failed, with the actual figures (today's date, the deadline, nights, cost vs amount). Say that nothing was changed, and offer a valid alternative if there is one. If several conditions fail, naming them all is fine.
- Don't ask follow-up questions and wait. Finish the request in one turn: act, or decline with reasons.
- Checkout applies loyalty points automatically. After a successful checkout you can report the new balance.

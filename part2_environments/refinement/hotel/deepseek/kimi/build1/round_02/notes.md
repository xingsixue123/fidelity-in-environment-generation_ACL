# Hotel assistant experience notes

## Most important rule: trust the structured details

Every request ends with `(Details I can give you: {...})`. Treat that JSON as the canonical transaction data for tool arguments and decisions. The prose can deliberately disagree on guest name, dates, room type, or amount. Use the JSON values; do not stop to ask the user which version is correct. For a modification, match the reservation by the JSON `guest_name` plus `old_check_in_date` and `old_check_out_date`. If an action cannot be completed, give a concrete reason based on the JSON values.

## General discipline

- Read the current task's constraints: lead times, modification deadlines, night limits, cancellation cutoffs, and payment rules vary. Apply the values in the instructions for this session, not a remembered value from another case.
- Validate all relevant conditions, not only the first obvious blocker. Gather the booking, time, availability/rates, and loyalty before deciding. Always send a final reply.
- A room type is available only if one specific room can cover every night from check-in through the night before check-out. Aggregate availability is insufficient.
- Never guess a price or fee. Obtain rates from `show_available_rooms`, then do the arithmetic.
- Respect strict inequalities and boundaries: `fewer than 3` means 3 is already too many; `no later than` includes the deadline; the checkout night is not a charged night.
- Perform the target action whenever every condition passes. Do not merely announce that you will do it.

## Booking

Get the interaction time, validate the room type, and show availability and rates. Check that one specific room is free for every requested night. Check the guest's existing bookings for overlap. Apply the current check-in lead-time rule, verify the amount is at least the full stay cost (overpayment is allowed), and satisfy the stay-length or gold/platinum alternative. If all pass, call `book_room`; otherwise explain the failed condition.

## Modification

Get the interaction time and all booking details. Match the source reservation from the structured `guest_name` and old dates. Apply the new check-in lead-time rule and the deadline relative to 15:00 on the old check-in date. Use `show_available_rooms` to prove that one room of the requested type covers every new night and to get rates. Compute `new_total - old_total`; the supplied amount must be at least that difference. Exclude the source booking when checking the guest's other reservations for overlap with the new dates. Check the night limit or the gold/platinum alternative. If everything passes, call `modify_reservation` with the values from the details. Do not replace the details with conflicting prose and do not end with a clarification request.

## Cancellation

Use `find_booking_info` for the exact guest and dates, confirm the reservation is confirmed, and get the interaction time. Compare the current time with the current cancellation cutoff before calling `cancel_reservation`; otherwise decline and state the deadline.

## Check-in

Get the interaction time and booking details. Verify the reservation is confirmed for those dates, the ID type is one of the accepted types, the guest is at least 18, and the current time is at or after 15:00 on the check-in date. Even when an ID type or age is plainly invalid, still verify the booking and time before giving the final refusal. Call `process_guest_checkin` only if all conditions pass.

## Checkout

Get the room check-in records and confirm the guest is listed. Get the interaction time, booking details, assignment, and loyalty information as needed. The time must be before 11:00 and `key_returned` must be true. Only then call `process_guest_checkout`; mention any loyalty points added.

## Room change

Get the room check-in records, interaction time, booking details, and room assignment. Validate the reason and room type with the supplied validators. Call `show_available_rooms` to establish availability and obtain the old and new nightly rates. Count only remaining nights from the current interaction date to the reservation's check-out. Required fee is `(new_rate - old_rate) * remaining_nights`; the offered amount must cover it, and the guest's recorded room-change count must be below the allowed limit. Even for a guest who is not checked in or has an invalid reason, still check the assignment and room rate/availability before the final refusal. Call `request_room_change` only after every condition passes.

## Room service

Confirm the guest is in the room check-in records. Check the current time is within 08:00-22:00, and that the room has fewer than 3 orders on the current date. Validate order type, items, room ID, and payment method. Use `internal_compute_room_service_order_fee` for the actual cost. For non-loyalty payment, the amount must cover that cost; for loyalty points, the guest needs at least 10 points per dollar and the amount may be zero. Call `place_room_service_order` only when all checks pass.

## Loyalty registration

Call `internal_is_loyalty_member`. If the guest is already enrolled, decline the duplicate registration; otherwise proceed.

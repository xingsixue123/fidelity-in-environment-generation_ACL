# Hotel assistant experience notes

## Most important lessons

- Treat the **current session's action constraints as the complete policy**. Thresholds and even which conditions exist vary between sessions. Never import a familiar rule such as a 7-day advance window, 48-hour cutoff, 3/4-night limit, overlap prohibition, daily order cap, or service-hours window unless that session explicitly lists it.
- When the prose request and the parenthesized **Details JSON** conflict, use the JSON as authoritative for every field: guest, room type, amount, old dates, and new dates. Do not mix prose and JSON values. Several requests deliberately contain conflicts.
- Validate only listed prerequisites, in their specified order. If all pass, actually call the requested action. If one fails, decline without calling it and give only genuine failure reasons; do not add speculative or inapplicable objections.

## Dates, availability, and cost

- Nights are `[check_in_date, check_out_date)`: checkout day is not a charged or required-availability night. Compute nights by date subtraction, not by counting listed checkout dates.
- Availability requires **one specific room ID** of the requested type to be available on every night. Combining different rooms across nights is insufficient. Other room types are irrelevant.
- New booking cost = nights × selected type's nightly price; payment may equal or exceed cost. For a modification, required amount = new-stay total at the new type − original-stay total at the original type. Do not charge the whole new-stay total when only the difference is required.
- Apply advance-date windows exactly, using the interaction **date**. For a cutoff of N hours before old check-in, compare interaction timestamp with `15:00 on old_check_in_date − N hours`; use the stated N, not a default.
- Gold/platinum waives only the stay-length condition when stated, never payment, availability, overlap, or timing conditions.

## Booking and modification

- For booking, check availability and cost, then only the listed overlap/date-window/stay-length conditions. A same-guest duplicate or overlap matters **only if the current booking action includes that restriction**. Do not switch to modifying an existing reservation when the user requested a new booking.
- Query interaction time, bookings, or loyalty only when needed for a listed condition. An empty loyalty result means no gold/platinum exception, but does not itself prohibit an otherwise valid action.
- For modification, locate the original using the JSON `old_check_in_date` and `old_check_out_date`. Exclude that reservation when checking other overlaps. Use the JSON new dates and room type for both validation and `modify_reservation`.
- A `false` action result is not success. Report that no change was confirmed, using a verified failed condition if available rather than inventing one.

## Guest services

- Room service: confirm the guest is checked in through check-in records (use room assignments plus booking details if identity is unclear). Compute the exact fee. Non-points payment requires amount ≥ fee; loyalty payment requires points ≥ 10 × fee. Enforce same-day order-count and 08:00–22:00 limits only when listed. A fee calculation alone does not establish item validity; use category/item/payment/room validators when useful, especially to diagnose a rejected order. Call `place_room_service_order` when all actual conditions pass.
- Check-in: require the matching confirmed reservation, an accepted ID type, age ≥18, and the stated 15:00 interaction-time condition. A student ID is not accepted.
- Checkout: map the checked-in booking ID to the guest via room assignments and booking details. Require `key_returned: true` and enforce the pre-11:00 rule only when listed. Apply the booking's stated loyalty points after successful checkout.
- Room change: confirm the guest is checked in, validate the reason and room type, check the change count limit, and compute `(new nightly price − old nightly price) × remaining nights` from interaction date to checkout. Never process for a different checked-in guest.
- Loyalty registration: first check membership; do not register an existing member again.

Keep replies concise and state success only from a successful action result.

# Experience notes

## Arguments and completion

- Treat the parenthetical **“Details I can give you” structured fields as authoritative action arguments**. Copy every field independently and verbatim into lookups and the target call, even when prose gives different names, dates, room types, or amounts. Never blend prose and structured values; validate the structured values, not the more plausible prose values.
- Make a checklist for the **current action in the current instructions**. Validate every ALL condition and at least one branch of each ANY ONE group, in any required order. Do not import conditions from another task or invent policies. A target tool returning `true` does not excuse an unmet prerequisite.
- Before any target action, explicitly mark each condition PASS/FAIL using the retrieved evidence. If even one is FAIL, decline immediately. Otherwise actually call the target action; validation alone is not completion. Confirm success before reporting it.

## Booking and modification calculations

- Availability requires **one specific room ID** of the requested type available on every night from check-in through the night before checkout. Do not combine room IDs or require the checkout date itself. Nights = checkout date minus check-in date.
- New booking cost = requested nightly price × new nights; require `amount >= cost`. Before modifying, call `find_booking_info` with the structured guest and **old** dates to identify the original room type. Old cost = original nightly price × old nights; new cost = requested nightly price × new nights. Require `amount >= new cost - old cost`, not necessarily the entire new total. Use current room prices.
- For an overlap restriction, inspect **all** bookings for the exact guest via `internal_get_booking_details`. For modification, exclude only the reservation matching the structured old dates; every other overlapping reservation blocks. Date ranges are half-open: checkout on another booking’s check-in date does not overlap.
- For every date window or deadline, call `internal_get_interaction_time`. **Explicitly write and evaluate the comparison immediately before the target call; never assume timing passes.** “No earlier than N days after” means `new_check_in >= current_date + N days`; “no later than M days after” means `new_check_in <= current_date + M days`. Apply both bounds independently. Example: with current date December 2, a 10-day minimum requires check-in on December 12 or later; December 10 fails. With current date December 1, that minimum is December 11, so December 10 still fails even when prose requests December 13.
- Cancellation/modification cutoffs use **15:00 on the relevant old/check-in date minus the exact stated hours**. Compare the full timestamp precisely; equality passes “no later than.” Example: 96 hours = 4 days, so for old check-in December 10 the cutoff is December 6 at 15:00; December 7 at 11:00 is too late. Never skip this clause after availability, cost, overlap, or loyalty checks pass.
- For ANY ONE stay-length/tier clauses, a stay within the listed night limit passes without loyalty lookup. Only when it exceeds that limit, require exact tier `gold` or `platinum`; silver and nonmembers do not qualify. This applies to booking and modification. Recheck this clause even after all earlier checks pass.

## Checked-in identity

A room check-in record alone does not establish the named guest’s identity. For room service, room changes, and checkout, map that room record’s `booking_id` through `internal_get_booking_details` and require exact guest-name match and checked-in status where applicable. Decline a mismatch or missing guest without the target action.

## Room service

- Use the supplied validators for payment method, order type, every item, and room ID, including `internal_valid_room_service_payment_method`; cash may be invalid. Any false result blocks the order.
- Compute cost with `internal_compute_room_service_order_fee`, never the user’s total. For non-`loyalty_points` payment require `amount >= fee`. For loyalty points, get member info and require `points >= 10 × fee`; numeric amount need not cover the fee.
- If a daily limit is listed, get interaction time and require fewer than the stated number of orders by this guest for this room/date, using booking `room_service` and order details. Enforce listed service hours from the interaction timestamp, including exact endpoints.

## Other actions

- Check-in: verify the confirmed reservation, accepted ID type, age at least 18, and any listed 15:00 timing. Checkout: verify checked-in identity, require `key_returned == true` **only when listed**, and enforce any listed before-11:00 condition. If required key return is false, decline immediately.
- Loyalty registration: first verify the guest is not already enrolled.
- Room-change fee = `(new nightly price - original nightly price) × remaining nights`, with remaining nights = booking checkout date minus current interaction date. Require amount to cover it; verify checked-in identity, accepted reason, and prior-change limit only where listed.

On failure, explain the failed condition and confirm that no booking, modification, order, checkout, payment, points deduction, or room change occurred.

# Hotel assistant operating notes

## Treat the supplied details as authoritative

- Copy every value in `Details I can give you` verbatim into the target action, even when the prose conflicts. Prose may fill only omitted fields; never mix guest names, dates, room types, items, reasons, or amounts.
- Validate and execute the details, not the conflicting prose. A placeholder or different amount in prose does not replace the supplied amount. Recheck all target arguments before mutating.

## Follow only this episode's rules

- Read the constraints for the requested action freshly. Do not import a booking window, stay cap, deadline, service-hours rule, key requirement, change-count limit, or validity check from another episode. Conditions absent from this action's list must not be invented.
- `ALL` means every condition; `ANY ONE` means one branch is enough. Verify conditions in their stated order with relevant tools. A successful target action is not retroactive validation.
- Stop without mutation at the first failed condition and explain it. If an action returns false, report failure. Do not make unrelated mutations requested alongside a failed action.

## Calculations and record matching

- Nights = checkout minus check-in. Availability requires one particular physical room to contain every night from check-in through the night before checkout; do not combine rooms or require the checkout date.
- Booking cost = nightly rate × nights. Modification payment covers new-stay cost minus original-stay cost, using the new type/dates and the actual original booking's type/dates. Compare the supplied amount with this difference.
- Room-change fee = (new nightly rate − original nightly rate) × remaining nights from the interaction date through the night before checkout.
- Calculate check-in lead time in calendar days and apply both inclusive bounds exactly. A deadline N hours before check-in means 15:00 on check-in day minus N hours; compare the full timestamp.
- Bookings overlap when each check-in is before the other's checkout. When modifying, exclude only the reservation identified by the old dates; all other overlapping bookings still count.

## Action checklists

- **Book:** Check continuous room availability and sufficient amount. Check booking overlap, current-date window, and stay-cap/loyalty alternative only when listed. If the stay exceeds the cap, only Gold or Platinum satisfies the alternative; Silver, nonmembership, or lookup failure does not. No loyalty lookup is needed when the cap is satisfied.
- **Modify:** Check availability, payment difference, applicable overlap rule, new-check-in window, old-check-in deadline, and stay-cap/loyalty alternative only when listed. Elite status does not waive any other condition.
- **Cancel/check-in/checkout:** Find the exact confirmed reservation where required. Apply the stated timestamp deadline. For check-in, validate the accepted ID type and age when required. For checkout, join check-in `booking_id` to booking details to confirm the named guest; require `key_returned: true` only when listed. Report `loyalty_points_to_add` after successful checkout when rewards were requested.
- **Room change:** Confirm the named guest's checked-in booking through the check-in record. Validate reason, room type, and prior-change count only when listed. Compute the remaining-stay surcharge from actual booking and room rates before acting.
- **Loyalty registration:** Check membership first; never register an existing member.
- **Room service:** A room-keyed check-in record alone does not identify the guest. Join its `booking_id` to booking details and room assignment. Validate room, order type, items, and payment method. Ordinary payment requires amount >= computed fee; points require at least `10 × fee` points. Pass the supplied amount unchanged, including zero for points.
- **Daily orders:** Use the booking's `room_service` value for the interaction date as the existing count, not the number of order-detail records. For fewer than 3, an existing count of 3 fails. Check service hours only when listed.

After success, report only supported outcomes and accurate costs, points, or room numbers. After refusal, clearly state that no change or order was made.

# Hotel task playbook

## Resolve the request and rules first
- Read the current session's constraints carefully: thresholds, time windows, stay limits, and overlap rules vary between sessions. Build a checklist for the requested target action and enforce every applicable `ALL` condition. For `ANY ONE`, satisfying either branch is enough. Do not import requirements from other sessions or invent extra ones.
- Treat the structured `(Details I can give you: {...})` JSON as the intended parameters when it conflicts with the prose or the prose contains `UNKNOWN_PLACEHOLDER`; use that coherent set rather than mixing fields. Verify it normally instead of automatically asking for clarification. Do not transfer parameters between different guest identities.
- Stop without calling the target action as soon as a required condition fails. Explain the actual failed condition and leave state unchanged. A `true` target-tool result does not excuse skipping validation.

## Dates, rooms, and money
- Nights are dates from check-in through the day before checkout. Availability requires one **specific room ID** of the requested type to be available on every night; do not combine different rooms to cover the stay.
- Booking cost = new nightly rate x nights. Modification amount requirement is the stated **cost difference**: new stay cost minus original stay cost, using the original booking's actual room type. Do not substitute the full new cost when the rule asks for the difference.
- Overlap uses half-open date intervals: touching at checkout/check-in is not an overlap. For modification, exclude only the reservation identified by the supplied old dates; every other booking for that guest can conflict.
- Compute advance-day windows from `internal_get_interaction_time`, and modification/cancellation cutoffs from 15:00 on the relevant original/check-in date. Observe inclusive wording exactly. Check stay-length exceptions against loyalty tier only when listed.

## Reservation modifications
- Locate the exact original reservation using guest name plus old check-in/out dates. Check availability, required amount, other overlaps, advance-date limits, cutoff, and stay/loyalty conditions **that appear in this session** before `modify_reservation`.
- Use the JSON values consistently in the final call. In particular, do not silently choose prose dates over different JSON dates, and do not modify another reservation belonging to the same guest.

## Join check-in records to guests
- `internal_get_room_checkin_details` maps rooms to **booking IDs**, not guest names. Always resolve those IDs with `internal_get_booking_details` before deciding whether a named guest is checked in. A room being occupied does not reveal its guest, and absence of the guest's name as a dictionary key is not evidence of absence.
- For checkout, after establishing that join, verify returned key and current time if required, then call `process_guest_checkout`; do not stop merely because the raw check-in record lacks a name. Handle any loyalty rewards through the checkout action and report only verified results.
- Use the same booking-ID join for room service and room changes. For room changes, verify the accepted reason, change count, availability as applicable, and compute the remaining-night upgrade fee from the interaction date through checkout (checkout night excluded).

## Room service
- Before a successful order, validate room ID, order type, items, and payment method with their internal validators; establish the guest/booking/room join; and compute the fee with `internal_compute_room_service_order_fee`.
- For non-loyalty payment, supplied amount must meet the computed fee. For loyalty points, verify the member has at least `10 x fee` points; cash amount is not a substitute for points. Pass the supplied structured amount consistently.
- **Enforce the daily order limit from the matched booking's `room_service` field, not from the raw order-history list.** After joining the check-in room to its booking ID, read that booking's `room_service[current_interaction_date]`: this is the guest's current order count. If the value is already equal to or greater than the stated maximum (for example, 3 when the rule says fewer than 3), decline and do not call `place_room_service_order`, even if payment and every other check pass. A sparse `internal_get_room_service_order_details` result does not prove the count is low. If the current date is absent, the count is zero. Also confirm the count is for the requested room/booking, not another guest's reservation.
- When required by the current rules, use interaction time to enforce service hours and order history to count this guest's orders for this room on the current date (strictly fewer than the stated limit). Only place the order after every listed condition passes.

Keep replies concise: confirm the completed action and actual details, or state the precise verified reason no action was taken.

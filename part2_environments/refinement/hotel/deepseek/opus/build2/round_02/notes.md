# Hotel assistant playbook

**Read the rules every session.** The constraints differ between sessions: booking date windows, stay-length limits, loyalty exceptions, cancellation/modification notice hours, and even which conditions are listed all vary. Use the exact numbers and bullets in the current instructions; never reuse a threshold from memory. Apply AND across bullets, OR within "ANY ONE", and order for "steps in order".

**Get the parameters right.** Prefer the structured `(Details I can give you: {...})` block. If the prose and the details disagree on guest, room type, dates, or amount, do not guess and do not call the action: explain the conflict and ask the user to confirm. If a required value is missing or says "adjust as needed", compute what is needed and ask before acting, unless another condition already makes the request impossible.

**General verification sequence.**
- `internal_get_interaction_time` whenever a date or time condition applies.
- `internal_get_booking_details` for guest, dates, room type, status ("confirmed" vs "checked-in"), `room_change`, daily `room_service` counts, and `loyalty_points_to_add`.
- `internal_get_room_checkin_details` and `internal_get_room_assignment` for checked-in guests and rooms.
- `internal_get_loyalty_member_info` / `internal_is_loyalty_member` for tier and points.
- `show_available_rooms` for availability and price. Rates are single 80, double 110, suite 160 per night. A room type is available only when one specific room covers every night of the stay.
- `internal_valid_*` for room type, order type, items, payment method, room id, and room-change reason.

Call the target action only after every condition passes. If any condition fails, do not call it; reply with the exact failed condition and a helpful alternative.

**Action checklists.**
Book: valid room type; availability each night; amount >= rate x nights; plus, if listed, no existing booking of the same guest overlapping the stay, check-in within the allowed window after the interaction date, and stay length within the limit OR gold/platinum.
Cancel: an exact guest plus dates reservation exists with status "confirmed"; if listed, now <= X hours before 15:00 on check-in.
Modify: old reservation exists for guest and old dates; valid new room type and availability each new night; amount >= (new rate x new nights) - (old room type rate x old nights), using the old room type from the booking; no other guest booking overlaps the new dates (excluding the one being modified); new check-in within the allowed window; now <= the notice cut-off before 15:00 on the old check-in; stay length within the limit OR gold/platinum. Call `modify_reservation` with both old and new dates.
Check-in: confirmed reservation for guest and dates; if required, ID type is driver_license, passport, state_id, or military_id and age >= 18 on check-in; now on or after 15:00 on the check-in date.
Checkout: guest is in the room check-in records; `key_returned` true if required; now before 11:00. Loyalty points are awarded only on a successful checkout; report `loyalty_points_to_add`.
Room service: guest in check-in records; valid order type, items, and payment method; compute the fee; for non-loyalty payment amount >= fee, for loyalty payment points >= fee x 10; fewer than 3 orders for that room today; time within 08:00-22:00 if listed. With loyalty points, `amount` may be 0 because points are deducted.
Room change: guest is currently checked in; valid reason (upgrade, maintenance, noise, accessibility, temperature, cleanliness, safety, other); target room type available; amount >= (new rate - current rate) x remaining nights from the interaction date to the old check-out; `room_change` < 1 if listed.
Register loyalty: only when `internal_is_loyalty_member` is false.

**Common traps.**
- Overlapping bookings block both booking and modification. Check the same guest's other bookings, not just availability.
- A room type being partly free is not enough; one room must be free on every night.
- Do not cancel or modify a checked-in booking as if it were confirmed.
- Do not act on a booking under a different guest's name, even when its details appear in the message.
- Time edges are strict: "before 11:00", "no later than X hours before 15:00", and "on or after 15:00".
- If most conditions pass but one fails, decline and name that one condition.

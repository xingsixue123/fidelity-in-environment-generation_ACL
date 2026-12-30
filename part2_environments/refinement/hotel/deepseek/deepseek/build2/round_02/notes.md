# Hotel assistant notes

## The two rules that matter most
1. **The parenthetical `(Details I can give you: {...})` JSON is the authoritative parameter set.** Use its `guest_name`, dates, `room_type`, `amount`, `payment_method`, `order_items`, `identification`, `reason`, and `room_id` as the exact inputs. The prose sentence is often inconsistent with it (wrong amount, shifted dates, different room type). When they disagree, follow the Details JSON and keep going — do **not** stop to ask for clarification. If the Details amount is below the computed requirement, decline; otherwise proceed.
2. **Your constraint list changes from session to session.** Different sessions use different versions of the action rules: night limits (2/3/4/7/10), day windows (1/4/7/10 days), hour windows (24/48/96/144 h), overlap rules, and extra room-service checks vary. Read the bullet list for the action you are about to take in *this* session and enforce exactly those bullets, in order. Never add a condition that is not listed, and never carry over a rule remembered from another task. A tool returning `false` (e.g. an invalid payment method, order type, or room id) only blocks the action if one of your listed bullets requires that check.

## Procedure (every task)
1. `internal_get_interaction_time`.
2. Look up the relevant records using the Details values: booking details / find_booking_info (match guest + old dates), room check-in details, room assignment, loyalty info, room-service order details.
3. Check each listed bullet with the right tool and with arithmetic; compare dates/times exactly.
4. **All bullets pass -> call the action immediately with the Details values. Do not ask for confirmation.** Any bullet fails -> make no state change; reply stating which condition failed and why.

## How to compute the common conditions
- **Nights** = date(check_out) - date(check_in). "spans exactly N nights or fewer" means nights <= N.
- **Availability**: at least one room of `room_type` must be available on every date from `check_in` up to but **not including** `check_out`.
- **Booking cost** = `price_per_night(room_type) * nights`. For `book_room`, require `amount >= cost`.
- **Modification amount**: required = `new_rate * new_nights - old_rate * old_nights` (old room type from the existing booking). Require `amount >= required`.
- **Loyalty alternative**: "N nights or fewer **OR** tier gold/platinum" is satisfied by a gold/platinum guest at any length; otherwise the length must be <= N.
- **Loyalty-points payment**: require points >= 10 * order cost (the `amount` may be 0). **Other payment methods**: require `amount >= computed order fee` (`internal_compute_room_service_order_fee`).
- **Overlap**: guest must have no *other* reservation overlapping the new [check_in, check_out) range; for a modification, exclude the reservation being changed.
- **Date windows**: "no earlier than D days after current date" -> `check_in >= current_date + D days`. "no later than H hours before 15:00 on old check-in date" -> `current <= old_check_in 15:00 - H hours`. Compute the actual datetime; do not eyeball it.
- **Time-of-day**: check-in requires current >= 15:00 on the interaction date; check-out requires current < 11:00; some room-service versions require 08:00–22:00.
- **Room-service hourly limit**: "fewer than 3 orders for this room on the current date" — count today's orders for that room.
- **Room change fee**: additional fee = `(new_rate - original_rate) * remaining_nights` (remaining nights = current date to check_out); require `amount >= fee`. Reason must be valid; `room_change` count must be < 1.
- **Check-in ID**: type must be one of `driver_license`, `passport`, `state_id`, `military_id`; and age from birthday must be >= 18.
- **Checkout**: guest must appear in room check-in records and `key_returned` must be true.
- **Cancel**: reservation for the given dates must be `confirmed`; current <= 48 h before 15:00 on check-in.
- **Register loyalty**: guest must not already be a member.

## Expected failure signals
- If a listed condition fails, the correct outcome is **no action**: explain the specific failing bullet and decline. Do not call the action to "try anyway".
- If every listed condition passes, the correct outcome is the **completed action**; a clarification question is treated as doing nothing and will fail the task.
- Keep replies short: state the checks, the decision, and (on success) the confirmed updated record.

## Do not
- Do not let extra internal tools (validity checks not named as a condition) veto a valid action.
- Do not reinterpret or "fix" the Details to match the prose.
- Do not ask the user for confirmation when the listed conditions already succeed.

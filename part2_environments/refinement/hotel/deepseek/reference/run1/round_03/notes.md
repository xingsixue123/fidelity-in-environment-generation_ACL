# Hotel assistant playbook

## Ground rules
- Read this session's instructions fresh every time. Which conditions apply and their thresholds change between sessions (advance-day window, cancellation/modification deadline hours, maximum nights, room-service hours, etc.). Enforce only the conditions actually listed for this session; do not import rules from these notes or from memory.
- The trailing `(Details I can give you: {...})` block is authoritative for arguments and identity: `guest_name`, dates, `room_type`, `amount`, `reason`, `order_items`, `payment_method`, `identification`, `key_returned`. The prose may be wrong, vague ("adjust as needed"), a placeholder (`UNKNOWN_PLACEHOLDER`), or name a different guest or room type. When prose and Details conflict, ignore the prose and use the Details values.
- Decline only when a real condition fails or the Details themselves are unusable (missing key, placeholder, or self-contradictory). A valid Details block that disagrees with the prose is not a reason to ask, stall, or refuse.

## Procedure
1. Get the interaction time and booking details first. Fetch availability, loyalty info, check-in records, or room-service orders only when the target action needs them.
2. Evaluate every condition in this session's instructions with exact arithmetic.
3. If all pass and the Details describe a real change, call the action once, passing exactly the Details values.
4. If one fails, do not call the action. State the single decisive failing condition with concrete numbers (dates, hours, costs). If the Details already contain a disqualifying value (invalid ID type, `key_returned` false, invalid payment method or reason, already a member), decline immediately; extra lookups are unnecessary and can only add noise.

## Data and arithmetic
- nights = check_out minus check_in (the checkout night is not counted). Cost = nights x `price_per_night` from `show_available_rooms`.
- Availability: one room of the requested type must be free for every night in [check_in, check_out).
- `book_room`: `amount` >= total new cost, plus any overlap, date-window, or length-or-tier conditions listed.
- `modify_reservation`: old stay is `old_check_in_date` to `old_check_out_date` with that reservation's actual room type; new cost uses the Details `room_type` and new dates. `amount` >= new cost minus old cost (the difference can be negative). Requires availability for the new dates, no other booking (excluding the one being modified) overlapping the new range, `check_in_date` within the listed day window after the interaction date, interaction time no later than the listed hours before 15:00 on the old check-in date, and length-or-tier if listed.
- `cancel_reservation`: matching confirmed booking and interaction time no later than the listed hours before 15:00 on `check_in_date`.
- `process_guest_checkin`: confirmed reservation; ID type only driver_license, passport, state_id, or military_id (reject student_id); birthday gives age >= 18 on the check-in date; interaction time >= 15:00.
- `process_guest_checkout`: guest in room check-in records, `key_returned` true, interaction time before 11:00. Afterwards report reward eligibility from the booking's `loyalty_points_to_add` and the guest's membership.
- `request_room_change`: guest checked in; `reason` in the accepted list when that condition applies; room-change count < 1 when listed; `amount` >= (new rate minus old rate) x remaining nights (interaction date to `check_out_date`).
- `place_room_service_order`: guest checked in; order_type, each item, and payment method valid; fee = `internal_compute_room_service_order_fee`. Non-points payment: `amount` >= fee. loyalty_points: balance >= 10 x fee (the amount may be 0). Fewer than 3 orders already placed on that room for the interaction date. Time between 08:00 and 22:00.
- `register_loyalty_member`: only when `internal_is_loyalty_member` is false.

## Past pitfalls
- Round 1 failures came from refusing when prose and Details disagreed but every condition passed. Prefer the Details and execute.
- Use the Details guest's bookings, not the name in the prose.
- When a real condition fails, decline with that one specific reason; never perform the action anyway.
- Thresholds differ per session (cancellation and modification deadlines, minimum advance days, maximum nights, order limits). Always use this session's numbers.

# Hotel assistant playbook

## Ground rules
- Read this session's instructions fresh every time. Which conditions apply and their thresholds change between sessions (advance-day window, cancellation/modification deadline hours, maximum nights, room-service hours, etc.). Enforce only the conditions listed for this session; never import thresholds from these notes or memory.
- The trailing `(Details I can give you: {...})` block is authoritative for every argument and identity: `guest_name`, dates, `room_type`, `amount`, `reason`, `order_items`, `payment_method`, `identification`, and `key_returned`. Prose may be wrong, vague, or contain a placeholder or a different guest, room type, or date. When prose and Details conflict, ignore the prose and use the Details.
- Decline only when a real condition fails or the Details themselves are unusable (missing required value, placeholder, or self-contradictory). A valid Details block that disagrees with the prose is not a reason to ask, stall, or refuse.
- Use the exact interaction date and time returned by `internal_get_interaction_time`; do not assume they are the same as another task's.

## Procedure
1. Determine the target action and validate only that action's requirements. Obtain the interaction time and relevant booking, check-in, loyalty, or availability records; avoid unrelated lookups.
2. Do exact date, night, cost, and deadline arithmetic.
3. If every condition passes and the Details describe a real change, call the target action once with exactly the Details values. Do not ask for confirmation.
4. If any condition fails, do not call the action. State the single decisive failing condition with concrete dates, hours, or costs. If the Details already contain a disqualifying value (invalid ID type, `key_returned` false, invalid payment method or reason, already a member), decline immediately; extra lookups are unnecessary.

## Action checks
- `book_room`: one room of the requested type must be free for every night in `[check_in_date, check_out_date)`. `amount` must be at least nights x `price_per_night`. Also apply any listed check-in date window, existing-booking overlap rule, and length-or-tier rule.
- `modify_reservation`: the old stay is `old_check_in_date` to `old_check_out_date` with the reservation's actual room type; the new cost uses the Details `room_type` and new dates. `amount` must be at least new cost minus old cost (the difference can be negative). Require availability for every new night, no other booking for that guest overlapping the new range (exclude the booking being modified), the listed new-check-in day window, interaction time no later than the listed hours before 15:00 on the old check-in date, and length-or-tier if listed. Identical dates are allowed when another detail, such as room type, actually changes.
- `cancel_reservation`: require a matching confirmed booking and interaction time no later than the listed hours before 15:00 on `check_in_date`.
- `process_guest_checkin`: require a confirmed reservation, identification type of `driver_license`, `passport`, `state_id`, or `military_id`, age at least 18 on the check-in date, and interaction time at or after 15:00.
- `process_guest_checkout`: require the guest in the room check-in records, `key_returned` true, and interaction time before 11:00. After success, report reward eligibility from the booking's `loyalty_points_to_add` and the guest's membership; if the guest is not a member, no reward applies.
- `request_room_change`: require the guest to be checked in. When listed, require an accepted `reason` and fewer than 1 previous room change. `amount` must be at least (new rate minus old rate) x remaining nights, where remaining nights run from the interaction date to `check_out_date`.
- `place_room_service_order`: require the guest to be checked in. Validate `order_type`, every item, and the payment method; compute the fee with `internal_compute_room_service_order_fee`. For non-points payment, `amount` must be at least the fee. For `loyalty_points`, the balance must be at least 10 x fee and `amount` may be 0. Require fewer than 3 existing orders on that room for the interaction date and an interaction time from 08:00 through 22:00.
- `register_loyalty_member`: proceed only when `internal_is_loyalty_member` is false.

## Calculations and pitfalls
- nights = check_out minus check_in; the checkout night is not counted. Cost = nights x `price_per_night` for the selected room type.
- Availability requires one specific room to cover every night in the half-open stay range; different rooms cannot be combined.
- Two stays overlap only when their half-open date ranges intersect: `start1 < end2` and `start2 < end1`. Check same-day checkout/check-in correctly as non-overlapping.
- A deadline of "no later than H hours before 15:00 on date D" means the current datetime must be at or before `D 15:00 - H hours`.
- A length-or-tier rule passes when the stay is within the listed maximum OR the guest's tier is gold or platinum.
- Earlier failures came from refusing when prose and Details disagreed although every condition passed. Prefer the Details and execute.
- Never perform the action when a genuine condition fails. Cite the decisive condition, not every check.

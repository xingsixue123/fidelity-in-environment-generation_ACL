# Hotel assistant playbook

**How to treat the request**
- Each session has its own instructions; read the exact constraints and thresholds fresh, because they change between sessions (minimum advance days, deadline hours, maximum nights, etc.). Never reuse a number from memory.
- The trailing `(Details I can give you: {...})` block holds the authoritative tool arguments: `guest_name`, dates, `room_type`, `amount`, `reason`, `order_items`, `payment_method`, etc. The prose is only a paraphrase and may be wrong (wrong amount, room type, dates, or a placeholder like UNKNOWN_PLACEHOLDER). When prose and Details disagree, do not stall and do not ask the user to reconcile them; use the Details values.
- Exception: ask/decline only if the Details themselves are unusable — missing or placeholder values, self-contradictory, or describing no real change (new dates equal old dates with no room/amount change) while the prose asks for one.

**Decision procedure**
1. Fetch state as needed: interaction time, booking details, loyalty info, availability, room assignments, check-in/room-service records.
2. Evaluate every condition in this session's instructions, in order, with exact arithmetic.
3. If all conditions pass and the Details describe a real change, call the action tool with exactly the Details values. Do not substitute numbers from the prose.
4. If any condition fails, do NOT call the action; state the single decisive failing condition with concrete numbers.

**Calculations**
- nights = check_out minus check_in (the checkout night is not counted). Cost = nights x price_per_night from `show_available_rooms`.
- `book_room`: amount must be at least total new cost.
- `modify_reservation`: amount must be at least new cost minus old cost.
- Availability: one room of the type must be free for every night in [check_in, check_out).
- Time gates: compare `internal_get_interaction_time` to "X hours before 15:00 on old check-in" and to the check-in window "no earlier than N days / no later than M days after the interaction date".
- Length-or-tier: if the stay exceeds the allowed nights, the guest needs gold or platinum.
- Overlap: exclude the reservation being modified; any other overlapping booking blocks the action.

**Per-action checks**
- `book_room`: availability, amount, no overlapping booking, date window, length-or-tier.
- `cancel_reservation`: confirmed booking with those dates; check-in 48h-before-15:00 rule.
- `modify_reservation`: availability, amount >= cost difference, no other overlapping booking, date window, deadline, length-or-tier.
- `process_guest_checkin`: confirmed reservation; ID type in driver_license/passport/state_id/military_id (student_id is invalid); birthday gives age >= 18; interaction time >= 15:00.
- `process_guest_checkout`: guest in room check-in records; `key_returned` true; time before 11:00. If asked about rewards afterward, check membership and report `loyalty_points_to_add`.
- `request_room_change`: guest checked in; amount >= rate difference x remaining nights (interaction date to checkout); reason must be in `show_room_change_options`; room-change count < 1.
- `place_room_service_order`: guest checked in; valid order type/items; for non-points payment amount >= computed fee; for loyalty_points the amount may be 0 but points must be >= 10 x fee; fewer than 3 orders for that room today; time between 8:00 and 22:00.
- `register_loyalty_member`: only if the guest is not already a member.

**Lessons from round 1**
- Both failures came from stopping on a prose/Details disagreement when the Details were valid and every condition passed. Prefer the Details and execute; do not refuse or ask for confirmation in that case.
- When a real condition fails, decline with that specific reason rather than performing anyway.
- Verify the named guest's actual booking; Details may reference a different guest than the prose.
- Use the thresholds printed in this session's instructions, not fixed assumptions.

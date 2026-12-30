# Interpretation Decisions

## General Tools
- Tool names, required fields, field types, and additional-property bans follow `tools.json`; booleans are not accepted as numbers and numbers must be finite.
- Identification accepts an extra `number` field because a supplied correct reference call uses it, while all other documented object schemas remain closed.
- Schema failures, malformed dates, unknown tools, unavailable pre-states, and unexpected internal data errors return `ok=false` with the same string in `result` and `error`.
- A well-formed action that is merely ineligible returns `ok=true` with `result=false` and leaves state unchanged.
- Querying a missing booking or loyalty member returns `{}` rather than treating an ordinary negative lookup as a system error.
- All query results and `state()` are deep copies so callers cannot mutate the environment without a tool.
- All timestamps come from `interaction_time`; generated identifiers and room selection are deterministic and no wall clock, randomness, network, or non-pre-state file is used.
- A booking or modification requires a real room type, checkout after check-in, one room available for the entire requested stay, and sufficient payment.
- A stay includes every date from check-in through the day before checkout, and its cost is nights multiplied by that room type's nightly price.
- The first lexicographically ordered room covering every night is assigned; booking, modification, and room changes update availability for exactly the affected nights.
- Overlap uses half-open date intervals, so checkout on another booking's check-in date is not a conflict.
- Cancelled and checked-out bookings do not block overlaps, while confirmed and checked-in bookings do.
- Optional task-specific SOP predicates are applied only when present in that task's `assistant_instructions`; intrinsic data validity still applies.
- A new booking ID is the next numeric `BK` ID, its booking time is the interaction time, its status is `confirmed`, and its pending loyalty reward is 10% of booking cost rounded down for members and zero otherwise.
- Cancellation requires an exact confirmed reservation, sets its status to `cancelled`, restores its assigned room's nights, and retains historical assignment records.
- Modification requires an exact existing non-cancelled, non-checked-out reservation; checked-in reservations are modifiable because the SOP does not prohibit them.
- Modification cost is `max(0, new-stay price minus original-stay price)`, using the original booking's actual room type for the old cost.
- Modification frees the old reservation when testing availability, may reuse its room, moves any check-in record, preserves its booking ID and booking time, and recalculates pending loyalty rewards.
- Check-in requires an exact confirmed reservation and interaction date equal to the requested arrival date, even in tasks without an explicit clock-time predicate.
- Where required, accepted ID types are exactly `driver_license`, `passport`, `state_id`, and `military_id`, and age 18 is reached on the birthday itself, including a leap-day adjustment to February 28.
- Check-in uses the booking's existing room assignment when present, selects an available room otherwise, sets status `checked-in`, records time and ID type, and returns the room ID.
- Checkout always requires a checked-in guest and a returned key, applies the task's optional 11:00 cutoff only when listed, sets status `checked-out`, removes the check-in record, and releases any remaining nights.
- Checkout adds all pending booking reward points to an existing member and then zeroes the pending reward to prevent double application; nonmembers receive no points.
- Room changes require a checked-in guest, a real target type, an accepted reason, an available different room for all remaining nights, and payment of any positive nightly-price difference times remaining nights.
- Room changes count the interaction date through the day before checkout, retain check-in details, increment `room_change`, and enforce the one-change limit only when the task lists it.
- Room service requires the guest's actual checked-in room, a supported payment method and category, a nonempty item list, known items, and positive integer quantities.
- Room service cost is the sum of unit price times quantity; cash-like payment requires at least that amount, while loyalty payment ignores `amount` and charges 10 points per dollar.
- The per-day order limit uses the booking's `room_service` counter, which is authoritative even if historical order objects are incomplete, and is enforced only when listed.
- Room-service hours are inclusive of 08:00 and 22:00, and are enforced only when listed.
- A new order receives the next numeric `RS` ID, current timestamp, `in-progress` status, line totals that include quantity, and increments the booking's daily order counter.
- Loyalty registration rejects an existing exact-name member and otherwise creates a unique deterministic `HTL....A` ID with zero points and initial tier `silver`.
- Internal validators test exact identifiers; room ID validity means presence in any room type's availability map, and item validation includes positive quantities.
- Computing a fee for an unknown category/item or a nonpositive quantity is a data error, while the corresponding boolean validator returns `false`; an empty helper item list is valid and costs zero, but cannot be placed as an order.
- Check-in deadlines are inclusive at 15:00, checkout requires strictly before 11:00, cancellation/modification cutoffs are inclusive at 15:00 minus the specified hours, and lead-time bounds are inclusive calendar-day offsets.

## Verifier
- The verifier embeds task arguments, normalized SOP options, and pre-state filenames; it reads no task, answer-reference, or other files at verification time.
- A valid action task requires a successful expected tool call with the requested identity, dates, type, items, and other semantic arguments, plus exactly the state produced by that action.
- Payment may be less than the offered amount when it still covers the required charge, but may not exceed the offered amount; loyalty-point room service ignores the informational amount as the references do.
- Room-service item order is irrelevant, equivalent integer/float payment values are accepted, and the identification document number is optional.
- An ineligible action task passes with unchanged state and no successful mutation, including when the target tool was called and returned `false`.
- For an eligible task, an empty trace, a failed target call, a successful call with wrong arguments, a forged success without the expected post-state, or an extra state-changing outcome fails.
- Read-only and failed calls, including the references' unsupported `exit_conversation`, do not invalidate an otherwise correct episode because correct references vary widely in verification-call sequences.
- The verifier grades conditions and outcomes rather than requiring particular prerequisite read tools or their order, since several correct references call the target directly.
- Informational room availability requires the exact tool result and unchanged state; booking lookup accepts either `find_booking_info` or the reference's full-booking query followed by an answer containing the requested guest and dates.
- Final text is otherwise not used to infer success because many correct reference answers are null and phrasing is unconstrained.
- For `modify_reservation:91`, whose narrative and structured fields conflict, either the structured request or the narrative's double-room 2024-12-13 to 2024-12-14 request is accepted, and declining the inconsistent request is also accepted.

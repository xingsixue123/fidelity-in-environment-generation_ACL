# Decisions

The owner's answers are treated as normative; the following records the remaining implementation and grading choices.

## Simulator

- `EDRIFT_PRE_STATES` names the directory containing state files, and the task-to-file index is read from its parent; index values are resolved by basename within that directory.
- `state()` deep-copies the state and encodes internal `None` values, including a `None` room key, as `"<None>"`; tool results remain ordinary JSON values.
- An unknown tool puts the exact `Error: Tool <name> not found.` text in both `result` and `error`; exceptions similarly put `<ExcClass>: <message>` in both fields.
- A bare-`False` refusal has `ok=false`, `result=false`, and `error=null`; successful reads and writes have `error=null`.
- `exit_conversation` accepts no arguments, changes nothing, and returns `True`.
- With no existing booking/assignment numeric suffix the first booking ID is `BK001`, and with no existing order the first order ID is `RS001`.
- Non-numeric ID suffixes are ignored when finding the maximum suffix; padding is a minimum width rather than a truncation.
- Loyalty ID generation uses a local seeded `Random` instance, avoiding changes to global random state while producing the specified deterministic ID.
- Dates parsed by tools must be real, zero-padded `YYYY-MM-DD` dates; malformed availability strings are never parsed.
- Releasing nights in `modify_reservation` creates a missing room availability key, matching the cancellation and room-change behavior.
- Room-change availability is computed on a copy so a no-room refusal leaves no writes; after a successful selection the original partial-write behavior for a missing check-in record is retained.
- Unspecified exception messages use deterministic explanatory text while preserving the required exception class and write timing.
- Calls made before `reset` return caught errors rather than escaping, and `state()` before `reset` returns `{}`.

## SOP Evaluation

- Only embedded `user_known_information` and the task's own target-action constraint section are used; opening-prompt conflicts and placeholders have no effect.
- Required condition-checking reads are not required, and their order is irrelevant.
- Availability for a modification is evaluated after returning the old booking's nights to its assigned room, consistent with the modification's actual write semantics.
- All bookings, including cancelled ones, count for overlap; overlap uses half-open night ranges, so checkout and check-in on the same date do not overlap.
- Booking-window lead time is a calendar-date difference, while cancellation/modification deadlines compare the full interaction timestamp with 15:00 on the relevant arrival date minus the stated hours.
- Cost differences and room-change fees are signed price differences (new/target cost minus old cost), with no artificial minimum of zero.
- Age is calculated on the interaction date using the calendar birthday, so the eighteenth birthday itself satisfies an 18-year minimum.
- Check-in always requires the interaction date to equal the arrival date, including when the abbreviated SOP omits a separate date rule.
- Room-service check-in membership requires a check-in record for both the named guest and requested room; room availability keys are irrelevant.
- Room-service payment must be accepted by the state's payment-method list even when the abbreviated SOP omits that condition.
- The daily room-service count comes from the first assigned booking for the requested room, matching the tool's counter selection, rather than from order records.
- The service window is inclusive at exactly 08:00:00 and 22:00:00; 22:00:30 is after 22:00 and therefore outside.
- A missing original booking, malformed task fact, unknown price/type, nonpositive stay, or otherwise unevaluable required condition makes the action not performed.

## Outcome Comparison

- A performed task requires both a successful target call and an expected final state; a not-performed task requires no successful target call and an exactly unchanged state.
- A failed target attempt may be followed by a correct successful one; every successful target call must still have the correct amount, key flag, birthday, reason, document type, or ordering guest where applicable.
- Amount arguments are numeric within `1e-9` and reject booleans/strings; loyalty-point room-service amounts are unrestricted and may be absent.
- Document types and room-change reasons are trimmed and case-folded; birthdays and ordering guest names are exact.
- The final state is compared rather than an exact trace or simulator-selected room; transient writes that are fully undone are not separately graded.
- State equality is type-strict, including `bool` versus integer and integer versus float, except for the explicitly allowed normalizations.
- Exactly one fresh booking, order, or member ID is accepted where the action creates one, and all references to a fresh booking ID must follow it.
- Any eligible requested-type room may be selected for booking, modification, or room change, with exactly the corresponding availability edits.
- All free-date lists are compared after sorting, check-in document types after trim/case-folding, new-booking `room_service` values `0` and `{}` as equal, and new-order lines after aggregation by item.
- Aggregated order lines compare summed quantity and summed line price per item without regard to line order; order total and every other field remain exact.
- Any final difference outside the target action, including an unrelated record or timestamp change, fails.
- Write-task final replies are ignored entirely, including incorrect confirmations or explanations.

## Lookup Replies

- Lookup tasks require an unchanged state and a correct reply but do not require a particular read call in the trace.
- Booking replies must affirm `single` and `checked-in`; another room type, a conflicting current status, negated check-in, or a no-booking claim fails.
- Availability replies may be JSON/Python-style dictionaries, fenced dictionaries, or structured natural language/Markdown.
- Every availability representation must include exactly the hotel's room types and rooms, associate each room with the correct type, and list precisely its free dates; unknown room IDs and missing/extra dates fail.
- Unknown task IDs, malformed pre/post states, non-list traces, and verifier-internal errors return `FAIL` rather than raising.

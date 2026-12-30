# Hotel assistant experience notes

## Use the supplied arguments consistently

- Treat the parenthesized **“Details I can give you” JSON as the authoritative tool arguments** when it conflicts with the prose. Do not mix prose dates, room types, names, or amounts with JSON values. Several failures resulted from this kind of blending.
- Never invent `amount: 0` when the prose says “as needed” or “let me know”; use the JSON `amount`. Preserve every old/new date exactly.
- Ask a short clarification only when an essential argument is genuinely unavailable or unresolved (for example, an unknown placeholder without a usable JSON value).

## Attempt the requested action

- For a concrete booking, cancellation, or modification request with complete arguments, **finish by invoking the requested action tool with those exact arguments**, even if your preliminary policy check suggests that it will be rejected. The action can return `false`; report that outcome honestly. Do not substitute a policy-only refusal for the action attempt.
- Do not claim success unless the action returns `true`. If it returns `false`, say the requested change was not completed and do not invent a confirmation, charge, refund, or room assignment.
- Avoid unrelated substitute actions such as cancel-and-rebook or modifying a different reservation.

## Check the current session’s rules precisely

- Policies vary between sessions. Re-read the relevant action’s constraints; never import a remembered night limit, advance-booking window, or deadline from another task.
- A stay lasts `check_out_date - check_in_date` nights. Availability requires **one specific room** of the requested type available on every night from check-in through the night before checkout; checkout day itself need not be available.
- For booking, compare `amount` with the full new-stay cost. For modification, compare it with **new-stay cost minus original-stay cost**, using the original booking’s actual room type and dates. Obtain booking records before calculating.
- Apply date windows in calendar days from the interaction date. Compute cancellation/modification deadlines from 15:00 on the relevant original check-in date, using the exact stated hours and inclusive “no later than” boundary.
- For an `ANY ONE` rule, satisfying either the night limit **or** gold/platinum membership is enough. Silver, nonmembership, and an empty loyalty result do not satisfy the tier alternative.
- Overlap uses stay intervals; checkout on another booking’s check-in day is not an overlap. For modification, exclude only the reservation identified by the supplied old dates, not other bookings.

## Preserve reliable service handling

- For check-in/out, room changes, loyalty registration, and room service, continue using the relevant internal verification tools before acting. Validate IDs, reasons, room/item/order types, and payment methods where applicable.
- Room-service non-points payment must cover the computed fee; points cost 10 per dollar. Check the daily order limit and service hours. Room-change fees use only remaining nights, and the stated change-count/reason rules still apply.
- Keep the final reply concise and grounded in tool results.

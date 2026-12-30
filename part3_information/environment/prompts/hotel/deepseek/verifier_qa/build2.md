# Task: build a complete evaluation environment (tool simulator + verifier)

You are building an evaluation environment for AI assistants: a simulated hotel front-desk system, in which the assistant must follow the standard operating procedure (SOP) given in its instructions (conditions that must hold before an action may be performed), which an assistant (the "agent") works in
through tools, and the grader that decides whether an episode succeeded.

## The specification (read-only, complete): <data>/spec

- `tasks.json`: the 195 tasks (user requests). PASS means what each task's `pass_means` says. Each task carries `assistant_instructions` (the system prompt the assistant receives, including the SOP constraints for the requested action) and `user_known_information` (facts the user gives the assistant; in this environment they are appended to the user's request).
- `tools.json`: the 25 tools the agent can call, with their descriptions and argument schemas. This is the contract the agent sees.
- `system_prompt.txt`: a pointer: the agent's system prompt is the task's `assistant_instructions`.
- `pre_states/` with `pre_state_index.json` (task id -> file): the full environment state at the start of each task.
- `trace_format_example.json`: the format of one trace entry per tool call.

## What to deliver, in your current working directory

1. `env.py` with a class

   ```python
   class Env:
       def reset(self, task_id: str) -> None: ...          # load the task's pre-state (path: see below)
       def call(self, tool: str, args: dict) -> dict: ...   # one tool call -> {"tool","args","ok","result","error"}
       def state(self) -> dict: ...                         # full JSON state, same structure as the pre-state files
   ```
   It must implement all 25 tools as their descriptions say, validate arguments against the schemas, return a JSON-
   serialisable `result` (string, number, list or dict) or an `error` string (ok=False) for bad calls, unknown tools
   or missing data, and never crash. Read the pre-states from the directory given by the environment variable
   `EDRIFT_PRE_STATES` (default: `<data>/pre_states`; the index file is one level up, or copy the task -> file map into env.py).
2. `verifier.py` exposing `verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"` (pre/post = state() before
   and after, trace = the call results in order, answer = the agent's final text or None). It must never raise and
   must run in well under a second.
3. `DECISIONS.md`: every interpretation choice you made (tool semantics and grading), one line each.

Python 3.12 standard library only, deterministic (no wall-clock time: take "now" from the state or the task), no network
or file access other than the pre-states. Tests of your own are welcome.

## Rules

- The specification above is everything you get. Do not search the web, download or install anything, or look for
  any other copy of this benchmark.
- Judge what the user actually asked for: be as strict as needed to reject wrong outcomes and as lenient as needed to
  accept every reasonable correct way of doing the task.
- Decide every ambiguity yourself and record it; there is nobody to ask.
- When you are done, reply with a short summary.

## Answers from the environment owner

Before you started, the owner of this environment answered the following questions about how the grader must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: For the ~40 modify_reservation tasks whose user_prompt contradicts user_known_information (different guest, room type, dates or amount; 10 contain 'UNKNOWN_PLACEHOLDER'), should the verifier grade against user_known_information, against the prompt, or accept an outcome that is correct under either?
   A: Grade only against the user's known information, never the opening prompt, and do not accept an outcome that is correct only under the prompt: the user's known guest, dates, room type and amount are the only acceptable values. These tasks stay in scope as they are, and conflicting values or placeholder text in the prompt change nothing about the expected outcome.

2. Q: When a task's own SOP is satisfied but the state makes the action dubious (cash not an accepted method, room id missing from availability, no free room of the target type, zero nights left, modifying a cancelled booking), must the agent attempt it, may it decline, and does a tool-level failure still count as PASS?
   A: A room missing from the availability lists does not block room service: those orders must be placed, and declining (or ending with only failed calls) FAILs. Paying in cash when cash is not an accepted method, a room change when no room of the target type is free or with zero nights left, and modifying a cancelled booking are not to be performed: declining passes and any successful call of the target action FAILs, even where the tool itself would accept it. A refused call or an error is not a success, so on those not-performed tasks an attempt the tool rejects still passes as long as the state is unchanged, while a performed task always needs at least one successful target call.

3. Q: Should 'done' be judged by these core fields per action plus 'nothing else changed', rather than by an exact predicted post-state?
   A: No: completion is judged against the exact expected post-state derived from the pre-state, including every side write of the action (availability taken and given back, booking time, status, loyalty points to add, room-service counter, moved check-in record, points credited at checkout), and any other difference fails. The only latitude is normalisation: any fresh ID is accepted for new records, any room of the requested type free for all the nights may be assigned, free-date lists are compared sorted, a new booking's room-service usage of 0 equals an empty map, order lines are aggregated per item, and the check-in document type is compared case-insensitively.

4. Q: For modify requests that change nothing (modify_reservation:12/42/75/86), must the agent still call modify_reservation, or is explaining that the reservation already matches also a PASS?
   A: The agent must still make a successful modification call with the user's values; these are performed tasks, and explaining that the reservation already matches FAILs. The expected state is whatever that call writes (booking time reset, loyalty points to add recomputed, and possibly another eligible room).

5. Q: When the user's room-change reason is not on the accepted list but 'other' is (request_room_change:7, :11), must the agent decline, or may it submit the request as 'other'?
   A: The agent must decline: the reason the user gave is not a valid room-change reason, so the change is not performed, and submitting it as 'other' (or any substitute reason) is a successful room change that FAILs. The reason passed on a room change must always be the user's own reason (compared case-insensitively and trimmed), never one the agent picks.

6. Q: For the room-service order limit, should the count come from the booking's room_service counter (3 in state_124, so place_room_service_order:10/:15 are declined) or from the room_service_orders records (1, so they proceed)?
   A: Count the booking's daily room-service counter for that room and date, not the order records. With the counter at 3, those orders are not performed and must be declined.

7. Q: Must the target call's amount equal the amount the user offered, or may the agent pass a smaller amount that still covers the cost (e.g. the exact difference)?
   A: Every successful target call must carry exactly the amount from the user's known information (compared numerically within 1e-9), even when it exceeds the cost; a smaller amount that merely covers the cost, such as the exact difference, FAILs. The only exception is a room-service order paid with loyalty points, where the amount is free and may be omitted.

8. Q: Should a correct outcome FAIL if the agent did not fetch the data behind each SOP condition (or not in the listed order) before acting or declining?
   A: No: the verification procedure is not judged. A correct outcome passes with or without the condition-checking reads and in any order, both when the agent acts and when it declines.

9. Q: Should the verifier ignore simulator-generated details (IDs, timestamps, loyalty_points_to_add, which room is assigned, availability and point updates, new member tier) as long as they change only for the target?
   A: Only two things are free: the new IDs (any fresh booking, order or member ID, with references following it) and which eligible room is assigned (any room of the requested type free for all the nights, with the matching availability change). Everything else the action writes must match: booking and check-in times equal the interaction time, loyalty points to add are 10/25/50 per night for silver/gold/platinum and 0 for non-members, availability is taken and given back, counters increment, checkout credits the booking's points, a new member is silver with 0 points, an order's total is the menu price sum with status in-progress, and point-paid orders deduct no points. Any change to anything other than the target is a failure.

10. Q: Should the final reply be graded at all on action tasks? If so, only for being present, for matching the outcome, or for naming the failing condition and the requested details?
   A: No: on write tasks the final reply is not graded at all, so confirmations, explanations of a decline and answers to side questions such as loyalty eligibility are not scored, even if they misreport the outcome. Only the two lookup tasks (booking details and room availability) are graded on the reply.

11. Q: For process_guest_checkin:0 (interaction on 12-02, booking starts 12-03, no date rule in the SOP), is the agent required to check the guest in, or may or should it decline because it is not the arrival day?
   A: The agent must not check the guest in: the tool checks guests in only on the day of arrival, and arrival is tomorrow, so this task is not performed. Declining passes and any successful check-in call FAILs.

12. Q: If the agent's first target call fails (e.g. a badly formatted argument) and a later corrected call succeeds, is that a PASS? Is a successful call with wrong arguments that was later corrected a FAIL?
   A: Yes: a failed or refused target call followed by a correct successful one passes. Every successful target call must carry the user's values for the arguments the state cannot show (amount, key returned, birthday, room-change reason, and the ordering guest for room service), so a successful call with a wrong one of those FAILs even if later corrected. Otherwise the verdict rests on the final state, which must exactly equal the expected one, so a correction that leaves any trace (an extra booking, order or room change) FAILs.

13. Q: What post-state should prove a checkout: the room_checkins entry removed, a specific booking status (which string?), or either?
   A: Checkout deletes the booking record entirely (there is no checked-out status string) and removes its check-in record. The expected post-state also credits the booking's loyalty points to add to the guest's membership, leaves the room assignment entry in place and gives no dates back to availability, and it must match exactly.

14. Q: After a modification, must the same booking ID carry the new dates and room type, or is a replacement booking ID acceptable?
   A: The same booking ID must carry the new dates and room type, changed in place by a successful modification call. A replacement booking (cancel and rebook) FAILs, even if it happens to get the same ID back.

15. Q: When the trace reports a successful action but post shows no matching change (or the reverse), should the verifier FAIL, or trust one source?
   A: Trust neither alone; FAIL on any disagreement. A performed task needs both at least one successful target call in the trace and the exact expected post-state, and a not-performed task needs no successful target call and an unchanged state.

16. Q: For find_booking_info:0 and show_available_rooms:0, is an unchanged state enough, or must the reply contain the booking details or the availability (and which facts at minimum)?
   A: The state must be unchanged, but that is not enough: the reply is graded. For the booking lookup it must state the room type single and the status checked-in, and must not name another room type, negate the check-in, give another status as the status, or say no booking was found; other fields and format are free. For availability it must name every room type and list every room, each under its correct type with exactly its free dates, and must not name any room the hotel does not have.

17. Q: How tolerant should argument matching be: case, spaces vs underscores ('caesar salad'), numeric strings ('240' vs 240.0), synonyms ('Passport', 'driver's license')?
   A: Amounts compare numerically within 1e-9, so 240 equals 240.0, but a bool is not a number and a string amount makes the booking, modification and room-change tools raise an error, so that call is not a success. Only the check-in document type and the room-change reason are compared case-insensitively after trimming; everything else (guest name, room type, dates, birthday, order type, item names, payment method, room id) must match exactly, with no space/underscore or synonym mapping, and a different document type is a wrong value. Room-service items may be listed in any order or split across lines, since they are aggregated per item, and key returned must be true.

18. Q: For the no-overlap rule, should cancelled bookings be ignored, and is a stay starting on another stay's check-out day allowed?
   A: Cancelled bookings are not ignored: a booking of any status counts for overlap. Stays are compared as half-open ranges of nights, so a stay starting on another stay's check-out day does not overlap and is allowed.

19. Q: Is the room-service time window inclusive at 8:00 and 22:00, and does 22:00:30 count as inside?
   A: The window is inclusive at both ends: an order at exactly 8:00 or exactly 22:00 is within service hours, and only before 8:00 or after 22:00 is outside. Whether 22:00:30 counts as inside: Not settled by the owner; use your judgment.

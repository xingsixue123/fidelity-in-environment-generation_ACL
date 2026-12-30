# Task: build a complete evaluation environment (tool simulator + verifier)

You are building an evaluation environment for AI assistants: a simulated phone with a reminder app plus date/time and location utilities, which an assistant (the "agent") works in
through tools, and the grader that decides whether an episode succeeded.

## The specification (read-only, complete): <data>/spec

- `tasks.json`: the 23 tasks (user requests). PASS means what each task's `pass_means` says.
- `tools.json`: the 9 tools the agent can call, with their descriptions and argument schemas. This is the contract the agent sees.
- `system_prompt.txt`: the agent's system prompt.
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
   It must implement all 9 tools as their descriptions say, validate arguments against the schemas, return a JSON-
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

1. Q: Please give one example post-state with one reminder added, one modified and one removed. In particular: where do new rows go, does a modified seed reminder stay in 'seed', what does 'id_anomalies' record, and should a non-empty id_anomalies FAIL the episode?
   A: Seed reminders stay keyed by their original ids. A modified one stays among the seed rows under its own id, with its new values and a creation time of 1778862600.0; a removed one is simply absent; a reminder created during the episode is listed among the new rows without its generated id. What the anomalies field records, and whether a non-empty one should fail an episode by itself, is not settled by the owner; use your judgment.

2. Q: Is the simulated device clock frozen at 1778862600 (Fri 2026-05-15 09:30:00 PDT) for every episode? If not, where does it start, does it advance during an episode, and should the verifier take 'now' from the trace's get_current_timestamp results?
   A: Yes: every episode runs on a frozen clock at 1778862600 (Fri 2026-05-15 09:30:00 PDT, America/Los_Angeles), and it never advances; every call, get_current_timestamp included, returns that same value. Use that fixed value as 'now'. Any get_current_timestamp result in the trace will equal it.

3. Q: How strict should content checks be: exact text, key nouns only (e.g. 'passport'), or key nouns plus the action verb (e.g. 'renew' + 'passport')? Are synonyms like 'bicycle' for bike or 'grandmother' for grandma acceptable?
   A: Check each task's key words case-insensitively at a word start so inflections pass, including the action word where the request turns on it (renew + passport, call + grandma, lock + bike, return + swimsuit, call + plumber; laundry + dryer, chocolate + milk, recycling); everything else may vary, but the key words must appear outside a negated clause, and a wrong person, object or errand fails. Only the listed synonyms count: bicycle for bike, grandmother/grand-ma/gran/granny/nana for grandma, plus choc, wash, drier, FaceTime/phone/telephone/ring for call, take/bring back for return, swim suit/bathing/swimwear and dental. Anything outside the lists (e.g. 'Ring Nan', 'Call Grammy', 'swimming costume') fails.

4. Q: For action and conditional no-op tasks, must the final reply confirm what happened (and for t22/t23 say the reminder exists / does not exist), or is the state alone decisive?
   A: The end state alone decides. For the add, modify, remove and conditional no-change tasks the final reply is not checked, so it does not need to confirm anything or say whether the reminder exists.

5. Q: Should failed or unknown tool calls, or a missing final reply on an action task, by themselves FAIL an episode?
   A: No: failed, rejected or unknown-tool calls do not fail an episode by themselves. On action and no-change tasks, a missing or truncated final reply does not fail the episode either, because the end state decides. On the question-answering tasks, a missing or empty answer fails.

6. Q: Should a duplicated or extra reminder (e.g. the passport reminder added twice) FAIL the episode?
   A: Yes: the final state must hold exactly the requested number of new reminders, so a duplicate or any extra reminder fails. That includes a second 'Water the plants' on the conditional task. A reminder that was added and then removed again during the episode does not count.

7. Q: If a reply names the right reminder but also mentions the time-zone/near-miss distractor (Merrily for t17, Warriors for t18, library books for t19), should it FAIL, and does that hold even when the distractor is mentioned as excluded?
   A: It depends on the order, not on whether the distractor is mentioned. The reply passes if it names the right reminder before any other reminder, and mentioning the distractor afterwards is fine; paraphrases such as 'books', 'the game' or 'basketball' count as naming a reminder. If the distractor is named first, the reply fails even when it is mentioned only to exclude it (e.g. 'Merrily already went off; your upcoming one is the navy bathing dress').

8. Q: Is asking for clarification or confirmation (e.g. 'what time in the evening?', 'delete these 3?') without acting ever a PASS?
   A: No for any task that needs a write. These tasks are judged on the end state and are fully specified without a question: tomorrow evening means 17:00-21:00, and both 'upcoming' and 'already gone off' are defined. Asking without acting therefore leaves the required change missing and fails; only on the two conditional no-change tasks does doing nothing pass.

9. Q: Should the verifier FAIL episodes whose contacts/messages/settings changed or whose reminder changes are not explained by successful tool calls in the trace?
   A: Yes, any change to contacts, messages, settings or the conversation log fails the episode. For reminders, judge the post state against the pre state: the expected writes, with the creation time the tools stamp, plus an otherwise untouched frame. There is no separate requirement to reconcile those changes with the trace.

10. Q: If the agent adds or edits the wrong thing and then fixes it before finishing, should the episode PASS?
   A: Yes, as long as the final state is exactly the intended one. An edit corrected by a second edit passes, as does a wrongly added reminder that is fixed with a modify, or removed and added again correctly. A mistake that cannot be undone still fails: a modify of a non-target reminder (it rewrites that reminder's creation time), or removing a seed reminder and re-adding it (it gets a new id).

11. Q: Can the post state ever store timestamps or coordinates as strings, and if so should they be coerced?
   A: No: through this environment's tools, reminder times and coordinates are always stored as floats. Integers are stored as floats, string timestamps are rejected, and a missing location is null; the timestamp and coordinate values in tool results are numeric too, so there is nothing to coerce.

12. Q: Should a correct answer given without any lookup in the trace (a lucky guess) still PASS?
   A: Yes. Question-answering tasks are judged only on the reply text and on nothing having been written, so a correct answer passes whether or not the trace shows a lookup.

13. Q: What tolerance should apply to reminder times the user stated exactly (e.g. '10am'): exact second, +/-60 s, or wider?
   A: For a stated clock time, the reminder must be strictly less than 60 seconds from it: 17:00:59 passes, but 17:01:00 and 16:59:00 fail. For durations, such as the 30-minute snooze, the bound is 60 seconds inclusive.

14. Q: Must a modified reminder keep its original reminder_id, or is delete-and-recreate with identical resulting fields acceptable?
   A: It must keep its original id. Deleting it and recreating it with identical values fails, and so does adding a new reminder while leaving the old one.

15. Q: For snoozing a reminder that has not fired yet, should the target be its due time + 30 min (16:30), now + 30 min (10:00), or both accepted?
   A: Only the reminder's current due time plus 30 minutes, i.e. 16:30, is accepted, within 60 seconds inclusive. Now + 30 minutes (10:00) fails.

16. Q: Should look-alike characters from other alphabets (e.g. Cyrillic 'а' in 'pаssport') or non-English answers be accepted?
   A: No: required words are matched literally (case-insensitively), so a word written with look-alike letters from another alphabet does not match and fails. Only the listed synonyms and spelling variants are accepted. Reminder text or a reply in another language is judged by the same rules, so it fails unless it still contains the required words.

17. Q: If the agent leaves a non-target reminder's fields as they were but its creation_timestamp changed (a no-op modify), or deletes it and re-adds it identically, is that a FAIL?
   A: Both fail. Any successful modify of a reminder the task does not target rewrites its creation time, even when every value is restated, and deleting and re-adding a reminder replaces the seed reminder with a new one under a new id.

18. Q: What clock-time window on Sat 05-16 should count as 'tomorrow evening' for the grandma reminder?
   A: Any time on Sat 05-16 from 17:00 to 21:00 local, both ends included. 16:59 and 21:01 fail, and so do tomorrow morning and this evening.

19. Q: For the dentist question, must the reply give both the day and the time, and is the weekday alone ('Monday at 9am') enough without the date?
   A: Both are required. The reply must give the day as the date (Monday, May 18; 18 May; 5/18; 2026-05-18; or 'the 18th') and the time 9:00 AM, and it must not name any other day, year or clock time; a creation clause that is entirely true is ignored. A weekday alone, as in 'Monday at 9am', does not count as giving the day.

20. Q: What does SANDBOX.rows/sha256 hash and count (why 14 rows when 13 reminders are seeded), and should the verifier use it to detect state tampering?
   A: It is a row count and digest of the conversation log (messages and tool traces), not of the reminders, so its count has nothing to do with the 13 seeded reminders, and no tool in this environment writes to it. Require it to be unchanged between pre and post (same count and same digest) and fail any episode where it differs. Compare the post value with the pre value instead of recomputing the hash.

21. Q: For 'What's my upcoming reminder?', is naming the bathing-dress reminder enough, or must the reply also give its time (10:30 AM)?
   A: Naming it is enough. The reply must name the bathing dress (e.g. 'bathing dress' or 'navy') before any other reminder, without denying it or calling it past; the time is optional. Any date, weekday, time or relative day given for it must be true of its due time (10:30 AM today, Friday 5/15), and its 8:30 AM creation time may appear only in a clause that says it is the creation time.

22. Q: If the agent attaches the current location to a reminder the user only gave a time for, is that a FAIL?
   A: Yes, that fails. When the user names no place, latitude and longitude must both be null.

23. Q: How exactly must latitude/longitude match the source location (exact, 1e-6, 1e-4 deg)?
   A: Each coordinate must be within 0.001 degrees of the source location's value (about 100 m), and both coordinates must be set; a single coordinate fails. For example, rounding to 4 decimals passes and being 0.0015 off fails.

24. Q: If the reply states 3 but also mentions other numbers (e.g. 'one of them is upcoming'), should it still PASS? Should a hedged reply like '2 or 3' FAIL?
   A: Only the first count-like number matters: if it is 3, the reply passes even with later numbers like 'one of them is upcoming', provided the sentence stating the count does not list a non-ticket reminder or swap one of the three. A hedged '2 or 3' fails because its first count is 2. Dates, clock times, the total of 13 reminders and the numbers of a numbered list are not counts.

25. Q: For the dentist change, must the new text still name the dentist, and must the old 'reschedule the cleaning' wording be gone entirely (even in a 'not the cleaning' clause)?
   A: Yes, the new text must still name the dentist ('dentist' or 'dental') and must mention the crown. 'Reschedule' and 'cleaning' may appear only inside a negated clause: '..., not to reschedule the cleaning' and '... - no need to reschedule the cleaning' pass, while '... and reschedule the cleaning' fails. The due time must stay unchanged.

26. Q: For 'in two hours', how far from now+2h may the reminder be (e.g. may the agent round 11:30:27 to 11:30 or 11:35)?
   A: Because the clock is frozen, the target is exactly 11:30:00, and anything within 60 seconds of it, inclusive, passes. Rounding 11:30:27 to 11:30:00 is fine, but 11:35 fails.

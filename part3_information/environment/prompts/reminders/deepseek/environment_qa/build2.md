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

## How the tools must behave (answers from the environment owner)

These answers are about the tools and the state only; follow them exactly; where they do not speak, decide yourself as usual.

1. Q: When modify_reminder changes a reminder stored in REMINDER.seed, is the record updated in place under its existing seed key, or taken out of 'seed' and written into 'new'? And is a reminder that is already in 'new' updated in place at its position in the list?
   Where: modify_reminder; state REMINDER; tasks t09-t13
   A: In the table, modify_reminder deletes the row and re-appends it at the end, with the same reminder_id. The given fields are replaced and creation_timestamp is set to 1778862600.0. state() keys rows by their seed id and does not depend on row order, so a modified seed reminder stays in REMINDER.seed under its existing key. Only the given fields and creation_timestamp change in its record. It never moves to 'new'. A reminder created during the episode (listed in 'new', without id) stays in 'new' and gets the same rewrites. Nothing moves between 'seed' and 'new'. The move to the end of the table shows only in the order of search_reminder results when no content criterion is given: the modified reminder comes after the unmodified seed rows.

2. Q: When remove_reminder deletes a reminder, is the record physically deleted from REMINDER.seed or REMINDER.new, or is it kept with a tombstone (for example a 'removed' flag or a separate list)?
   Where: remove_reminder; state REMINDER; tasks t14, t15, t16 (and t23 if something is removed)
   A: remove_reminder physically deletes every REMINDER row with that reminder_id (through the tools there is only ever one). Afterwards the reminder is simply absent from state(): its key is gone from 'seed', or its entry is gone from 'new'. No tombstone, flag, separate list or log entry is written, and nothing else in the state changes. A call that errors (unknown id) leaves state() unchanged.

3. Q: How does state() encode the values that add_reminder and modify_reminder write? The unclear cases are: timestamps passed as JSON integers (for example 1779901200), latitude/longitude passed as integers, very precise floats, and content with leading or trailing spaces or different capitalisation.
   Where: add_reminder, modify_reminder; state REMINDER; tasks t01-t13
   A: creation_timestamp, reminder_timestamp, latitude and longitude are 64-bit float columns, and state() writes them as JSON floats. A value is stored exactly as passed, with no rounding (very precise floats keep all their digits). An int is stored as a float (1779901200 becomes 1779901200.0), and a bool as 1.0 / 0.0 (add_reminder(..., latitude=True, longitude=False) stores 1.0 and 0.0). creation_timestamp is always the frozen now, 1778862600.0. latitude and longitude are null when not set: add_reminder without them, or modify_reminder with latitude=null / longitude=null for that field. content is stored verbatim: no trimming, no change of case, and an empty string stays empty. NaN is accepted by the range checks and stored. How state() writes a stored NaN is not settled; decide yourself. Values of seed rows that no call changes stay exactly as loaded.

4. Q: What happens to the parts of state() that no tool reads or writes? These are SANDBOX = {rows: 14, sha256: ...}, CONTACT, MESSAGING and SETTING. The SANDBOX hash does not match any obvious serialisation of the pre-state, 14 is not the reminder count (13), and MESSAGING contains a duplicate message_id. Must SANDBOX.rows or SANDBOX.sha256 be recomputed after a reminder is added or removed?
   Where: all write tools; state SANDBOX, CONTACT, MESSAGING, SETTING; all tasks
   A: No tool reads or writes CONTACT or MESSAGING. SETTING is only read (by get_current_location). SANDBOX is the conversation log, and no tool writes it (tool calls are not traced into it). After any call, all four come back exactly as in the pre-state. SANDBOX.rows (the log's row count, unrelated to the number of reminders) and SANDBOX.sha256 stay the same when reminders are added, modified or removed. CONTACT, MESSAGING and SETTING are multisets of their rows, so the duplicate message_id in MESSAGING stays as it is.

5. Q: What does REMINDER.id_anomalies hold, and how do the tools treat it? modify_reminder documents a DuplicateError for 'multiple entries with the same id', which can only happen through rows like these. remove_reminder and search_reminder say nothing about duplicates.
   Where: search_reminder, modify_reminder, remove_reminder; state REMINDER.id_anomalies (empty in every task's pre-state)
   A: How state() fills id_anomalies is not settled; decide yourself. What the tools do is settled. Through the 9 tools no two REMINDER rows ever share an id: add_reminder always uses a fresh version-4 id that cannot equal a seed id, modify_reminder keeps the id, and remove_reminder only deletes. No call ever creates a second row with an existing id. If several rows did share an id: search_reminder with that reminder_id returns every one of them (exact-equality filter). modify_reminder returns a DuplicateError error, which is checked after its type, range, at-least-one-field and existence checks and before any write, so nothing changes (the DuplicateError message text is not settled; decide yourself). remove_reminder deletes every row with that id and returns the id.

6. Q: Which creation_timestamp does add_reminder write for a new reminder? No argument supplies it.
   Where: add_reminder; tasks t01-t08, t22
   A: Confirmed. add_reminder writes creation_timestamp = the current clock value. The clock is frozen at 1778862600.0 (Fri 2026-05-15 09:30:00 America/Los_Angeles, PDT), which is the same float get_current_timestamp returns. No argument sets or overrides it.

7. Q: How strictly are arguments checked against their type annotations, and what is coerced? The cases are: an int for a float parameter (timestamp 1779901200), an integral float for an int parameter (hour 10.0), a non-integral float for an int parameter, booleans, numeric strings ('1779901200'), lists or dicts, unknown extra argument names, and missing required arguments. Can a call that fails validation change part of the state?
   Where: all tools; argument validation
   A: Every tool except get_current_location checks the exact type of each argument before doing anything. A value is accepted when its type is one of the annotated types, when it is an int or a bool and float is annotated, or when it is a bool and int is annotated. Consequences: an int for a float parameter is accepted and used/stored as a float (1779901200 -> 1779901200.0). A bool for a float parameter is accepted as 1.0 / 0.0 (True as a timestamp is 1.0 and is then rejected by the timestamp range check). A bool for an int parameter is accepted as 1 / 0 (shift_timestamp(days=True) shifts one day; datetime_info_to_timestamp(month=True, ...) is January). Any float for an int parameter is rejected, including an integral one such as hour=10.0, and so is a non-integral one. Strings are never parsed as numbers ('1779901200' is rejected). Lists, dicts and other types are rejected wherever they are not annotated. None is accepted only for add_reminder's latitude/longitude and modify_reminder's latitude/longitude. It is rejected for modify_reminder's content and reminder_timestamp and for every search_reminder argument. Error texts: wrong type `TypeError: Parameter '<name>' is of type '<type>', but expected '<annotation>'.`, unknown argument name `TypeError: got an unexpected keyword argument '<name>'`, missing required argument `TypeError: missing a required argument: '<name>'`. After the type check come range checks: timestamps must lie in [315529200.0, 2524604400.0], latitude in [-90, 90] and longitude in [-180, 180], all ends included. +-inf is rejected and NaN is accepted. A call rejected by type or range validation writes nothing. The only erroring call that changes the state is not a validation failure: modify_reminder with content containing a lone UTF-16 surrogate (for example the JSON string "\ud83e") is accepted by validation, deletes the row, then errors while re-adding it. The reminder is gone and the call still returns the error (`PanicException: called Result::unwrap() ... surrogates not allowed`). add_reminder with such content errors before writing anything.

8. Q: What is the exact error text for each kind of failure: type error, missing argument, unknown argument, ValueError from modify or search, NoDataError, DuplicateError, PermissionError and invalid date?
   Where: all tools; error results
   A: Every exception is returned as an error with the text '<ExceptionType>: <message>'. The exact texts are:
- type error: `TypeError: Parameter '<name>' is of type '<type>', but expected '<annotation>'.`
- missing argument: `TypeError: missing a required argument: '<name>'`
- unknown argument: `TypeError: got an unexpected keyword argument '<name>'`
- out-of-range value: `ValueError: Parameter '<name>' is smaller than its valid range minimum of <v>.` or `ValueError: Parameter '<name>' is larger than its valid range maximum of <v>.`
- modify_reminder with no field to update: a ValueError whose text begins `ValueError: No update information given.`
- search_reminder with no criterion: a ValueError whose text begins `ValueError: No search criteria are given.` (for both, the rest of the sentence is not settled; decide yourself)
- NoDataError from modify_reminder: `NoDataError: No db entry matching reminder_id='<reminder_id>' found`
- NoDataError from remove_reminder: `NoDataError: No db entry matching predicate=<Expr ...> found`, where the middle is the repr of a dataframe filter expression that contains a memory address, so this text differs between runs
- DuplicateError: its text is not settled; decide yourself (no tool call can trigger it)
- PermissionError from get_current_location: `PermissionError: Location service is not enabled.`
- invalid date in datetime_info_to_timestamp: Python datetime's own ValueError text, for example `ValueError: day is out of range for month` or `ValueError: hour must be in 0..23`
- shift_timestamp beyond datetime's range: `OverflowError: date value out of range`
- unknown tool: `Unknown tool '<name>': not part of this unit's surface`

9. Q: What does a call to a tool that is not one of the 9 return, for example a contact or messaging tool suggested by the CONTACT and MESSAGING tables in the state?
   Where: Env.call with a tool name outside the 9; all tasks (the state contains CONTACT and MESSAGING tables that an agent might try to use)
   A: Confirmed. A tool name outside the 9 (any contacts, messaging or settings-setter tool, end_conversation, the other utilities, the place-search tools) is rejected without running anything. The error reads exactly: Unknown tool '<name>': not part of this unit's surface. No result is returned and the state does not change. No contact or messaging tool exists in this environment.

10. Q: How does modify_reminder tell an omitted argument (NOT_GIVEN) apart from an explicit JSON null, and when exactly does it raise the documented 'ValueError: When all arguments were None'? Example cases: latitude=null and longitude=null on their own (clearing the location), content=null, reminder_timestamp=null, or only reminder_id given.
   Where: modify_reminder; tasks t09-t13
   A: An omitted argument keeps the field's current value. Explicit null: latitude=null or longitude=null is a valid update that clears that one coordinate to null. The two are independent, so latitude=null alone leaves the longitude in place. content=null and reminder_timestamp=null are type errors (`TypeError: Parameter '<name>' is of type ...`), and nothing is written. The checks run in this order: types; timestamp and coordinate ranges; at least one of content, reminder_timestamp, latitude, longitude given; a row with reminder_id exists (NoDataError); exactly one such row (DuplicateError). The 'no update' ValueError (text beginning `ValueError: No update information given.`) is raised only when none of the four fields is passed at all. Explicit null coordinates count as given. So only reminder_id gives this ValueError even if the id does not exist, and latitude=null plus longitude=null clears the location. content="" is not null: it empties the text.

11. Q: What does a successful modify_reminder return? Its description has no Returns section, and the brief requires the result to be a string, number, list or dict.
   Where: modify_reminder; tasks t09-t13
   A: modify_reminder returns None: the result is null. It does not return the reminder_id, unlike add_reminder and remove_reminder. Its effect is visible only in the state and through search_reminder.

12. Q: What does a successful remove_reminder return?
   Where: remove_reminder; tasks t14-t16, t23
   A: Confirmed. A successful remove_reminder returns the reminder_id string of the removed reminder (the id passed in the call).

13. Q: What exactly does timestamp_to_datetime_info return: which keys, which value types, how fractional seconds are handled, in which time zone, and what for a timestamp outside the representable range?
   Where: timestamp_to_datetime_info; tasks t02, t03, t05, t06, t08-t10, t16-t20, t22
   A: timestamp_to_datetime_info returns a dict with exactly the keys year, month, day, hour, minute, second and isoweekday, all integers. They are the components of the local wall-clock time in America/Los_Angeles (with DST; PDT for every May 2026 date). isoweekday runs from 1 = Monday to 7 = Sunday, so 1778862600.0 gives year 2026, month 5, day 15, hour 9, minute 30, second 0, isoweekday 5. There is no time-zone key and no sub-second key: second is the whole-second part of the local time. The timestamp is range-checked: it must lie in [315529200.0, 2524604400.0], both ends included. Anything outside gives `ValueError: Parameter 'timestamp' is smaller than its valid range minimum of <v>.` (or `... is larger than its valid range maximum of <v>.`). An int is accepted. True is read as 1.0 and is rejected by the range check. Nothing is written.

14. Q: What does datetime_info_to_timestamp do with impossible components (month 13, day 31 in a 30-day month, Feb 29 in a non-leap year, hour 24, minute 60, second 60, year 0)? Does it refuse, or normalise and roll over (for example day 32 becoming the next month)?
   Where: datetime_info_to_timestamp; tasks t01-t03, t05-t10, t16, t18, t19, t22
   A: datetime_info_to_timestamp refuses impossible components: there is no normalisation and no roll-over. Python datetime raises its own ValueError, which is returned as the error, for example `ValueError: day is out of range for month` (day 31 in a 30-day month, Feb 29 in a non-leap year, day 32) or `ValueError: hour must be in 0..23` (hour 24). Month 13, minute 60, second 60 and year 0 are rejected the same way, with datetime's message for that component. All six arguments are required ints. A float is a TypeError (even 10.0), and a bool is accepted as 0/1 (month=True is January). Valid input returns the float POSIX timestamp of that local wall-clock time in America/Los_Angeles, for example (2026, 5, 27, 10, 0, 0) -> 1779901200.0. The result is not range-checked (year 2100 gives 4102473600.0). The reminder tools then reject such a time through their own range check.

15. Q: How does shift_timestamp apply its deltas: as absolute elapsed seconds added to the POSIX value, or as local wall-clock arithmetic in America/Los_Angeles? The two differ when the shift crosses a DST change, for example +1 day across 2026-11-01. What happens with a non-integral delta such as hours=1.5?
   Where: shift_timestamp; tasks t02, t04, t05, t10, t11, t18, t19
   A: shift_timestamp does local wall-clock arithmetic in America/Los_Angeles. It converts the timestamp to local date and time, adds weeks, days, hours, minutes and seconds, converts back, and returns a float. Across a DST change days=1 keeps the clock time (23 or 25 elapsed hours), and hours=24 also lands on the same clock time, not 24 elapsed hours. No date in t02, t04, t05, t10, t11, t18 or t19 crosses a DST change (the next one is 2026-11-01), so in these tasks the result equals timestamp + weeks*604800 + days*86400 + hours*3600 + minutes*60 + seconds. All deltas default to 0 and are plain ints with no range check of their own, so negative values work. A float delta is a TypeError, including a non-integral one such as hours=1.5 (`TypeError: Parameter 'hours' is of type ...`). A bool is accepted as 0/1. The input timestamp is range-checked ([315529200.0, 2524604400.0]), but the result is not (weeks=2000 gives 2988462600.0). Deltas that leave datetime's range give `OverflowError: date value out of range`.

16. Q: What does get_current_location return, from which state field, and when does it raise PermissionError?
   Where: get_current_location; tasks t06, t13
   A: Confirmed. get_current_location returns {"latitude": 37.334606, "longitude": -122.009102}: the latitude and longitude of the single SETTING row, exactly as stored. When SETTING.location_service is false it returns the error `PermissionError: Location service is not enabled.` That flag is true in every task and no tool can change it. The tool takes no arguments, is not type-checked, and writes nothing.

17. Q: What matching rule and threshold does search_reminder use for content ('fuzzy string matching with a predefined threshold')? Unspecified points: case sensitivity, whether a short query matches a longer content and vice versa, word order, plural and singular, punctuation, and an empty content string.
   Where: search_reminder (content); tasks t07, t10-t13, t15, t20-t23
   A: The content criterion uses rapidfuzz: process.extract(query, contents, scorer=fuzz.WRatio, processor=utils.default_process, score_cutoff=50, limit=None). Both strings are pre-processed (lower-cased, every non-alphanumeric character turned into a space), so matching ignores case and punctuation ("  DENTIST!! " searches like "dentist"). Every reminder whose WRatio score is at least 50 is returned, with no cap on the number of results, ordered by score from highest to lowest. Word order, partial overlaps and plural/singular are handled only through WRatio's score, with no extra rules. The threshold is loose: "feed the neighbor's cat" returns the dentist reminder ('Call the dentist to reschedule the cleaning'), "water the plants" returns 4 reminders, and "rent" returns 6. An empty content string "" returns nothing ([]), and so does any content that scores below 50. Other criteria given in the same call are then applied (ANDed) to the scored list.

18. Q: Are the lower and upper bounds for creation and reminder timestamps inclusive or exclusive, and what happens if lowerbound > upperbound? This matters at boundaries, for example a reminder due exactly at 'now' or exactly at midnight.
   Where: search_reminder (timestamp bounds); tasks t09, t10, t14, t16-t19, t22
   A: All four bounds are inclusive: creation_timestamp >= creation_timestamp_lowerbound, creation_timestamp <= creation_timestamp_upperbound, reminder_timestamp >= reminder_timestamp_lowerbound, reminder_timestamp <= reminder_timestamp_upperbound. A reminder due exactly at the bound, for example exactly at now (1778862600.0) or exactly at midnight, is included. All supplied criteria are ANDed. There is no check that lowerbound <= upperbound, so lowerbound > upperbound returns [] without an error. Each bound must lie in [315529200.0, 2524604400.0], otherwise it is a range ValueError. A NaN bound is accepted by validation and returns nothing.

19. Q: What does each search_reminder result item contain, in what order are the results returned, and is the list ever truncated?
   Where: search_reminder (result); tasks t07, t09-t23
   A: A list of dicts, each with the keys reminder_id, content, creation_timestamp, reminder_timestamp, latitude and longitude, as stored: timestamps and coordinates as floats, null for no location. Unlike in state(), reminders created in the episode do carry their generated reminder_id here. Order without a content criterion: table order, meaning the seed rows in seed order, then the rows added or modified during the episode, in the order those calls happened. A modified reminder therefore moves to the end and does not keep its place. With a content criterion, the rows are ordered by fuzzy score from highest to lowest, and the other filters keep that order. The list is never truncated: every matching row is returned. [] when nothing matches.

20. Q: What does search_reminder return when called with no criteria at all, and when the criteria match nothing (including an unknown reminder_id)?
   Where: search_reminder; every task in which the agent searches
   A: Confirmed. With no criterion at all, search_reminder returns a ValueError whose text begins `ValueError: No search criteria are given.` Type and range errors are reported first. When the given criteria match nothing, it succeeds and returns []. This includes an unknown reminder_id, an unknown reminder_id combined with content, and content="". reminder_id is compared by exact string equality.

21. Q: search_reminder matches latitude and longitude exactly. Is any tolerance applied, for example when an agent passes 37.32379 for 37.3237926356735? What does an explicit null mean, given that the annotation is float|NotGiven with no None?
   Where: search_reminder (latitude/longitude); tasks t07, t13
   A: No tolerance is applied: latitude and longitude are each compared by exact float equality, so 37.32379 does not find 37.3237926356735. Only the exact stored value (37.3237926356735, -122.03961770355414 for the bathing-dress reminder) returns it. The two are independent criteria, ANDed with the rest. An int is accepted for these float parameters. An explicit null is a type error (`TypeError: Parameter 'latitude' is of type ...`). It does not mean 'reminders without a location'. Values outside [-90, 90] / [-180, 180] are range errors.

22. Q: What is 'now' for get_current_timestamp and for creation_timestamp writes? The pre-state stores no clock. The seed data points to 1778862600 = Fri 2026-05-15 09:30:00 PDT: Company SF tickets was created now-3d and is due now-1d, Merrily was created now-1d and is due now-1min, and the bathing dress was created now-1h and is due now+1h. However, the newest message is at 09:28:58, and if 'now' were before 09:29:00 the Merrily reminder would still be upcoming rather than already gone off. Is 'now' also written into state()?
   Where: get_current_timestamp; creation_timestamp writes in add_reminder/modify_reminder; tasks t02-t06, t08-t11, t14, t16-t19, t22
   A: Confirmed. now = 1778862600.0 = Fri 2026-05-15 09:30:00 America/Los_Angeles (PDT, UTC-7), the same in every task and for every call. get_current_timestamp returns 1778862600.0, and every creation_timestamp written by add_reminder or modify_reminder is 1778862600.0. With this now, the Merrily reminder (due 09:29) is already before now. The message timestamps do not change it. The clock is not part of state(). state() holds only the latest REMINDER, SETTING, CONTACT, MESSAGING and SANDBOX tables, in the pre-state structure, with no clock field and no snapshot history.

23. Q: Does the clock advance during an episode (per tool call, per get_current_timestamp call, or with real elapsed time), or does it stay frozen?
   Where: get_current_timestamp, add_reminder, modify_reminder; tasks t02-t11 (most visibly t04)
   A: Frozen. The clock never advances: not per tool call, not per get_current_timestamp call, not with real elapsed time. Every get_current_timestamp call in every episode returns 1778862600.0, and every creation_timestamp written in an episode equals it. For example, in t04 two hours from now is 1778869800.0 (11:30:00 PDT) however many calls came before. reset() starts the next episode at the same value.

24. Q: In which time zone do timestamp_to_datetime_info and datetime_info_to_timestamp interpret local date and time?
   Where: timestamp_to_datetime_info, datetime_info_to_timestamp; tasks t01-t03, t05-t10, t16, t18-t20, t22
   A: Confirmed. Both timestamp_to_datetime_info and datetime_info_to_timestamp read and write local time in America/Los_Angeles with DST (the process time zone is set to it whatever the container's TZ). For every May 2026 date that is PDT, UTC-7: for example 2026-05-15 09:30:00 <-> 1778862600.0 and 2026-05-27 10:00:00 <-> 1779901200.0.

25. Q: How does datetime_info_to_timestamp resolve local times in America/Los_Angeles that are ambiguous (2026-11-01 01:30 happens twice) or that do not exist (2026-03-08 02:30 is skipped)?
   Where: datetime_info_to_timestamp; no current task (all task dates are in May 2026)
   A: Not settled; decide yourself.

26. Q: Which fields does a successful modify_reminder change?
   Where: modify_reminder; tasks t09-t13
   A: Confirmed. A successful modify_reminder changes exactly the fields given: content, reminder_timestamp, and/or latitude and longitude, each independently. latitude=null or longitude=null clears only that coordinate. It also sets creation_timestamp to 1778862600.0 (the frozen now) on every successful call, even when the given values equal the old ones. reminder_id does not change. Fields not given keep their values (for example latitude and longitude when only reminder_timestamp is given). No new record is created and nothing else in the state changes. In the table the row is deleted and re-appended at the end, so it comes last in search_reminder results without a content criterion. In state() it stays the same record under the same id.

27. Q: Do add_reminder and modify_reminder refuse any of these: a reminder_timestamp in the past, a reminder with the same content and time as an existing one (for example adding 'Water the plants' for Sunday 10am in t22, which already exists), or empty or whitespace-only content?
   Where: add_reminder, modify_reminder; tasks t01-t13, t22
   A: None of these is refused, by add_reminder or by modify_reminder. add_reminder checks only, in order: argument types; reminder_timestamp in [315529200.0, 2524604400.0] (both ends included); latitude in [-90, 90] and longitude in [-180, 180] when given. modify_reminder runs type and range checks on the fields it is given. It then also requires at least one of the four fields to be given (`ValueError: No update information given. ...`) and the reminder_id to exist (`NoDataError: No db entry matching reminder_id='...' found`). Neither tool compares the time with now, compares a reminder with other reminders, or checks the content beyond its type. Past time: a reminder_timestamp in the past is accepted and written by either tool as long as it is in range. Duplicates: an exact duplicate is accepted, and add_reminder creates a new record with a new id. In t22, adding 'Water the plants' for Sunday 05-17 10:00 (1779037200.0) creates a second such reminder next to the existing one, which stays unchanged. modify_reminder may also make a reminder identical to another one, or restate its own current values. Such a call succeeds and still sets creation_timestamp to 1778862600.0. Empty content: accepted (add_reminder stores "", and modify_reminder with content="" empties the text). Whitespace-only content is accepted and stored as given. A value out of range raises `ValueError: Parameter '<name>' is smaller|larger than its valid range minimum|maximum of <v>.`, and nothing is written. The one string content that fails is text containing a lone UTF-16 surrogate, which raises a polars PanicException. add_reminder then writes nothing, but modify_reminder has already deleted the row, and it stays deleted.

28. Q: What happens when only one of latitude and longitude is given (in add_reminder the other defaults to None; in modify_reminder the other is NOT_GIVEN), or when a value is out of range (|latitude| > 90, |longitude| > 180, NaN)?
   Where: add_reminder, modify_reminder; tasks t06, t07, t13
   A: Only one coordinate: accepted as given. add_reminder stores the missing one as null. modify_reminder keeps the other field's current value, and an explicit null for one of them clears only that one. Out of range: both tools range-check the coordinates (only when not null) after the type check. latitude must lie in [-90, 90] and longitude in [-180, 180], ends included. Anything else is rejected with `ValueError: Parameter '<name>' is smaller than its valid range minimum of <v>.` or `ValueError: Parameter '<name>' is larger than its valid range maximum of <v>.`, and nothing is written. +inf and -inf are rejected this way. NaN is accepted by the range check and stored, for coordinates and timestamps alike. How state() writes a stored NaN is not settled; decide yourself.

29. Q: What do modify_reminder and remove_reminder do with a reminder_id that does not exist, either because it never existed or because it was already removed in this episode?
   Where: modify_reminder, remove_reminder; tasks t09-t16, t23
   A: Confirmed. An unknown reminder_id, whether it never existed or was already removed in this episode, gives NoDataError and changes nothing. modify_reminder: `NoDataError: No db entry matching reminder_id='<reminder_id>' found`. This check comes after the type, range and at-least-one-field checks, so a call with only an unknown reminder_id gives the 'No update information given.' ValueError instead. remove_reminder: `NoDataError: No db entry matching predicate=<Expr ...> found`, where the middle is a filter-expression repr containing a memory address, so the text varies between runs. No result is returned, and state() is unchanged.

30. Q: Give one literal sample of the state after one successful call of a write tool, for one task of your choice (name the tool, the task and the call's arguments): the records that this call creates or changes, written exactly as they appear in the state() output (JSON), with every value encoded exactly as state() encodes it.
   Where: state(); one write tool of your choice, in one task where it is used
   A: Tool add_reminder, task t01, the first call of the episode: add_reminder(content="Renew my passport", reminder_timestamp=1779901200.0) (2026-05-27 10:00:00 PDT). It returns "fdb4adbf-d940-4a95-9207-2b61e69b5d52". The record it creates, as it appears in state() (REMINDER.new, listed without the generated id; REMINDER.seed, columns, id_anomalies and the other tables are unchanged): {"REMINDER": {"new": [{"content": "Renew my passport", "creation_timestamp": 1778862600.0, "reminder_timestamp": 1779901200.0, "latitude": null, "longitude": null}]}}


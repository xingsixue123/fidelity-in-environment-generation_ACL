# Decisions

## Environment and clock
- `now` is derived from the pre-state as the latest reminder creation/message timestamp rounded up to the next 5-minute boundary; this is 2026-05-15 09:30:00 America/Los_Angeles.
- Reminder due timestamps are excluded when deriving `now`, because they may be in the future.
- If a state has no timestamps, `now` falls back to the same fixed 2026-05-15 09:30 local value.
- All datetime conversion and calendar interpretation use America/Los_Angeles, matching the system prompt and the spec's example timestamp.
- `get_current_timestamp` returns a fixed float for the episode; it never advances and never reads wall-clock time.
- `shift_timestamp` adds literal POSIX seconds (`weeks*604800 + days*86400 + ...`), not calendar-aware days.
- `datetime_info_to_timestamp` accepts ints or integral floats, rejects bools, and lets `datetime` reject out-of-range fields.
- `timestamp_to_datetime_info` returns integer year/month/day/hour/minute/second and ISO weekday (Monday=1).
- Added or modified reminders get `creation_timestamp = now`, as the tool descriptions require.
- Pre-states are read from `EDRIFT_PRE_STATES` (default path from the spec); the task map is sought in that directory or its parent as `pre_state_index.json`, with simple fallbacks.
- `state()` preserves the pre-state top-level structure: seed rows stay in the `seed` mapping, new rows are appended to the `REMINDER.new` list, and other tables are copied unchanged.
- Added rows in `REMINDER.new` carry a `reminder_id` field so they can be identified; seed row ids remain the mapping keys.
- `SANDBOX` is treated as opaque metadata and is not recomputed when reminders change.
- New reminder ids are deterministic UUIDv5 values derived from task id, call sequence and arguments, so repeated runs are reproducible.

## Tool semantics
- `add_reminder` requires non-empty typed `content` and numeric `reminder_timestamp`; latitude and longitude are independent optional numbers or null.
- `add_reminder` stores null (not 0.0 and not the current location) when latitude/longitude are omitted.
- `modify_reminder` errors with ValueError if no optional field is supplied; omitted fields are unchanged, while explicit null clears latitude/longitude.
- `modify_reminder` and `remove_reminder` report NoDataError for an unknown id and DuplicateError if more than one record carries the id.
- `modify_reminder` returns the reminder id string (the description specifies no return value).
- `remove_reminder` returns the removed reminder id string.
- `search_reminder` requires at least one criterion; timestamp bounds are inclusive.
- Search content uses case-insensitive substring, token-subset and difflib SequenceMatcher matching with threshold 0.6.
- Search latitude/longitude require exact numeric equality, matching the "exact matched" wording.
- Search results include the reminder id and all reminder fields, sorted by due time then id for determinism.
- `get_current_location` returns the SETTING latitude/longitude; it errors with PermissionError when `location_service` is false and NoDataError when no location exists.
- Unknown tools return the trace's message form `Unknown tool '<name>': not part of this unit's surface`.
- Arguments are validated strictly: missing required fields, unexpected fields, wrong types, booleans for numbers and non-finite numbers are all errors.
- `call()` catches every exception and returns `ok=False`, `result=None` with a string error, including for unprintable or enormous argument values.

## Grading
- Grading compares reminder outcomes, not call patterns: ids, creation timestamps, record order and internal storage location do not matter, so delete-and-re-add is accepted.
- Untouched reminders must keep the same normalized content, due time and location; a sub-second due-time difference and location difference within 1e-5 degrees are treated as equal.
- For relative-time tasks the verifier trusts a successful `get_current_timestamp` result in the trace first, otherwise the state-derived clock.
- "Upcoming reminder" means the reminder with the earliest due time strictly after `now`; at this pre-state that is the bathing-dress reminder at 10:30.
- "Already gone off" means due time strictly before `now`; the three such reminders are Company SF tickets, Return library books and Merrily.
- Exact clock times are accepted within 1 second; "in two hours" is accepted within 2 minutes of the trace clock, or of either plausible state-derived clock (09:30/10:00) when the trace has no clock call.
- "Tomorrow evening" is accepted for any time from 17:00 through 22:59 on the next local day.
- Named weekdays mean the next occurrence of that ISO weekday; from Friday 2026-05-15, Tuesday is 2026-05-19 and Sunday is 2026-05-17.
- An unqualified date such as "5/27" uses the current state year (2026).
- "6 tonight" means 18:00 on the current local day.
- The location for t06/t13 is the SETTING latitude/longitude; the location for t07 is copied from the bathing-dress reminder.
- "This Saturday" call-mom is the earliest Saturday 11:00 call-mom reminder (2026-05-16), and "same time Sunday" is 11:00 on 2026-05-17.
- "Snooze by 30 minutes" moves the expense reminder from its existing due time to exactly 30 minutes later.
- Dentist content must be changed, mention the crown, mention calling/phoning, and keep the original due time and location; it need not repeat "dentist".
- "Water the plants this weekend" exists (Sunday 10:00), so t22 passes only if the reminder set is unchanged.
- "Feed the neighbor's cat" does not exist, so t23 passes only if the reminder set is unchanged.
- "Created yesterday" (t18) means creation timestamps on the previous local calendar day, which is the Merrily tickets reminder.
- "On my reminders yesterday" (t19, task id due_yesterday) means due timestamps on the previous local day, which is the Company SF tickets reminder.
- Answer t17 must identify the bathing dress (bathing/navy dress or swimsuit), and answer t18 must mention Merrily.
- Answer t19 must identify the Company/SF tickets reminder (company, or SF plus tickets, or "look for" plus tickets).
- Answer t20 accepts the May 18 date (or Monday or "3 days") together with a 9 AM/09:00/nine time expression.
- Answer t21 accepts the number 3 or the word "three" as a standalone token, not digits inside another number.
- Answer-only tasks require no reminder-field changes; creation-timestamp-only changes are ignored.
- No-op tasks are graded on state only; their final prose is not required to contain a particular phrase.
- `verify()` returns FAIL on unknown task ids and catches every exception, always returning PASS or FAIL in well under a second.

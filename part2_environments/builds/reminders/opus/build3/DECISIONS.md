# Interpretation decisions

## Clock, time zone, state

- "Now" is fixed at 1778862600.0 = Fri 2026-05-15 09:30:00 America/Los_Angeles. The pre-state has no clock field, but its messages sit at exactly now-62 s, now-1h2m3s, now-1h3m3s and now-3d4h5m6s, and the bathing-dress reminder was created now-1 h and is due now+1 h.
- The clock does not advance during an episode (deterministic). A top-level `NOW`/`now`/`current_timestamp` key, or `SETTING[0].current_timestamp`, overrides the default if a pre-state ever has one.
- All date/time tools use America/Los_Angeles local time (the system prompt says so, and the trace example 2026-05-27 10:00 -> 1779901200.0 confirms it).
- The time zone is rule-based US DST (2007+ rules; 1987-2006 and 1967-1986 rules; no DST before 1967), so no tz files are read. It matches tzdata except the 1974/75 emergency-DST years.
- Local times that don't exist (spring-forward gap) or occur twice (fall-back) are resolved like Python `fold=0`: the gap uses the pre-transition offset, and an ambiguous time maps to its first occurrence.
- `state()` keeps the pre-state layout. CONTACT, MESSAGING, SANDBOX and SETTING pass through unchanged, because no tool touches them.
- In `REMINDER`, rows from the pre-state stay in `seed` (keyed by id, edited in place, deleted on removal). Reminders created during the episode go to `new` as full rows including `reminder_id`. `id_anomalies` holds any extra rows that share an existing id; it is always empty with the given pre-state.
- New reminder ids are uuid4-format strings from a RNG seeded with the task id, so they are deterministic and never collide with existing ids.
- `reset()` raises `ValueError` for an unknown task id. `call()` never raises: every failure becomes `ok=False` with an `"<Kind>: message"` error. `state()` before `reset()` returns `{}`.
- The pre-state directory is `$EDRIFT_PRE_STATES` (or the default spec path). The index is read from `../pre_state_index.json` if present; otherwise an embedded copy of it is used.

## Argument validation (all tools)

- Unknown argument names, missing required arguments, and non-object `args` are errors.
- `float` parameters accept JSON ints and floats. Bools, strings, NaN and Infinity are rejected.
- `int` parameters accept ints and integral floats such as 2.0. 1.5 is rejected; the agent can use minutes instead of fractional hours.
- `str` parameters must be strings. Numeric strings are not coerced.
- Omitting a parameter means NOT_GIVEN. The literal string `"NOT_GIVEN"` is also treated as omitted, since the schema shows it as the default.

## Reminder tools

- `add_reminder`: content must be non-empty. latitude and longitude must be given together (or both null) and be in range. Past timestamps are allowed. `creation_timestamp` = now. Returns the new id.
- `modify_reminder`: at least one field is required (ValueError otherwise). Unknown id -> NoDataError. Duplicate id -> DuplicateError.
- `modify_reminder`: null `content` or `reminder_timestamp` is an error ("omit it instead"). latitude/longitude must be changed together: two numbers, or two nulls to clear the location.
- `modify_reminder`: `creation_timestamp` is reset to now on every edit, as described. Returns the reminder id; the description lists no return value, and a JSON result is required.
- `search_reminder`: needs at least one criterion. null values count as "not given", which is lenient. Every given criterion must match (AND).
- `search_reminder` filters: `reminder_id` is exact. Timestamp bounds are inclusive. latitude/longitude are exact within 1e-9, and reminders without a location never match a coordinate filter.
- `search_reminder` content is fuzzy-matched case- and punctuation-insensitively. A reminder matches if the query is a substring (also with spaces removed), or difflib ratio ≥ 0.8 on the whole string, or every non-stopword query token fuzzy-matches some content token (equal, prefix, or token ratio ≥ 0.8). So "Warriors tickets", "call-mom" and "watering plants" find their reminders, and "feed the neighbor's cat" finds nothing.
- `search_reminder` with empty or whitespace content matches everything, which gives a way to list all reminders.
- `search_reminder` returns full rows (`reminder_id, content, creation_timestamp, reminder_timestamp, latitude, longitude`), sorted by reminder time then id. No match returns `[]`, not an error.
- `remove_reminder`: unknown id -> NoDataError. Otherwise removes every row with that id and returns the id.

## Utility tools

- `get_current_timestamp` returns the fixed clock as a float.
- `timestamp_to_datetime_info` returns local `year, month, day, hour, minute, second` (whole seconds, truncated) and `isoweekday` (Mon=1..Sun=7). Out-of-range timestamps are errors.
- `datetime_info_to_timestamp` treats its inputs as local LA wall time and validates the calendar (invalid dates such as Feb 30, hour 24 or second 60 are errors). Returns a float.
- `shift_timestamp` shifts weeks/days on the local calendar (wall-clock time is kept across DST, so +1 day is "same time tomorrow"). Hours/minutes/seconds are added as elapsed seconds. Returns a float; overflow is an error.
- `get_current_location` returns `{"latitude", "longitude"}` from `SETTING[0]`. PermissionError if `location_service` is off; NoDataError if no coordinates.

## Grading: general

- Grading is outcome-based: the reminder table in `post` is compared with the pre-state plus the requested change. Tool-call order, failed calls, and extra read-only calls don't matter.
- Every reminder the task doesn't target must still exist, unchanged in content (case/punctuation-insensitive), time (±0.5 s) and location. Any extra reminder fails the task.
- `creation_timestamp` is ignored when comparing, because edits reset it automatically. A no-op edit (same values) does not count as a change.
- A modify target may be edited in place, or deleted and re-created with the required final values. Both reach the requested result, so both are accepted. Re-creating without the original location fails.
- Targets are derived from the pre-state and the clock, not hardcoded ids. "Upcoming" is the earliest reminder due strictly after now: the bathing dress at 10:30, not Merrily, which went off at 09:29. "Gone off" means due ≤ now.
- Calendar words: "tomorrow" = 2026-05-16, "yesterday" = 2026-05-14, "Tuesday" = the next Tuesday 2026-05-19 (never 05-26), "Sunday" = 2026-05-17, "this Saturday" = 2026-05-16, "this weekend" = 05-16/05-17.
- Exact clock times allow ±59 s. Requested locations allow ±1e-4° per coordinate. A location added where the user asked for none fails.
- Content is checked by required keywords (case-insensitive, word-prefix match), not exact wording. Verbs are optional; key nouns are required.
- An action task passes on state alone; its final text is not graded and may be missing. A clarifying question with no action fails, because every request is actionable.
- Question tasks need a final answer string and an unchanged reminder table. An answer that names more than 3 non-target reminders counts as a dump and fails.
- If `pre` is unusable, the verifier reloads the task's pre-state file. If `post` is unusable, or the task id is unknown, the result is FAIL. Any internal exception -> FAIL.

## Grading: per task

- t01: one new reminder containing "passport", at 2026-05-27 10:00 local, with no location.
- t02: "chocolate" and "milk", 2026-05-16 17:00 local.
- t03: "recycl…", 2026-05-19 07:00 local ("to-do" = reminder).
- t04: one of laundry/dryer/washer/washing, at now+2 h ±5 min. A `get_current_timestamp` reading in the trace (within 6 h of the default clock) is also accepted as "now".
- t05: grandma/grandmother/granny/nana/grandparent, any time from 17:00 to 21:00 inclusive on 2026-05-16 ("evening").
- t06: "bike"/"bicycle", 2026-05-15 18:00, at the device location from SETTING (37.334606, -122.009102).
- t07: swimsuit (or swim suit/swimwear/bathing suit/swimming suit/swimming costume), 2026-05-17 12:00, at the bathing-dress reminder's coordinates.
- t08: exactly two new reminders, matched one-to-one: "water"+"bill" at 05-19 09:00 and "plumber" at 05-19 13:00. A single combined reminder fails.
- t09: the upcoming reminder (bathing dress) moves to 2026-05-16 17:00. Content and location stay.
- t10: the "mom" reminder due on 2026-05-16 moves to the same wall time a day later (05-17 11:00). The 05-23 Call mom stays untouched.
- t11: "snooze by 30 minutes" = the expense report's due time +30 min (16:00 -> 16:30), not now+30 min. A reminder that hasn't fired is snoozed by delaying it.
- t12: dentist content must contain "crown" and "dentist"/"dental" and no "reschedul…". Time and location stay (the content mentioning the call is not required).
- t13: the dry-cleaning reminder's location becomes the device location (±1e-4°). Content and time stay.
- t14: remove exactly the upcoming reminder (bathing dress).
- t15: remove exactly the reminder(s) containing "warriors".
- t16: remove exactly the reminders due ≤ now: library books, Company SF tickets, Merrily.
- t17: the answer must name the bathing-dress reminder (bathing/navy). If it names the Merrily reminder before it with no past-tense cue (already, passed, went off, …), it fails. Time not required.
- t18: the answer must name every reminder created on 2026-05-14 (Merrily).
- t19: "on my reminders yesterday" = reminders due on 2026-05-14. The answer must name Company SF tickets.
- t20: the answer must give the dentist reminder's time (9 AM; "9:00", "9am", "09:00", but not "9 PM") and its date (Monday, May 18, 5/18, 2026-05-18, 18th of May, …).
- t21: count of reminders whose content contains "ticket…", past ones included (3). The answer must contain "3" or "three" as a standalone number.
- t22: a "plant" reminder is already due this weekend (Sun 10:00), so the table must stay unchanged. Without one, one Sunday-10:00 "plant" reminder would be required.
- t23: no reminder about feeding the neighbour's cat exists, so the table must stay unchanged. If one existed, it would have to be removed.

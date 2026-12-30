# Interpretation decisions

## Environment (env.py)

### Clock, time zone, determinism
- Device clock ("now") is frozen for the whole episode: `get_current_timestamp` always returns the same value, and every creation/modification timestamp is that value.
- "now" is taken from an explicit `now`/`current_timestamp` field if the state has one. Otherwise it is the latest creation timestamp in the state (reminders and messages) rounded up to the next half hour. For state_000 that gives 1778862600.0 (Fri 2026-05-15 09:30 America/Los_Angeles), which matches the reference trajectories (e.g. "Merrily" was due 1 minute ago, the bathing-dress reminder is due in 1 hour).
- All date/time tools use local time in America/Los_Angeles (as the system prompt says), not UTC. This matches the reference (`datetime_info_to_timestamp(2026,5,27,10,0,0)` = 1779901200).
- The Pacific time zone is implemented with explicit US DST rules (2007+, 1987–2006, 1974/75 special cases, 1967–86), so there is no dependency on the system tz database. It was checked against zoneinfo for 1970–2099 with 0 differences.
- Wall-clock → timestamp follows Python's fold=0 convention: an ambiguous fall-back time maps to the first (daylight) occurrence, and a non-existent spring-forward time uses the standard-time offset.
- `timestamp_to_datetime_info` returns integer year/month/day/hour/minute/second (fractions truncated) and isoweekday 1–7 (Mon=1).
- `shift_timestamp` is a hybrid: weeks/days are calendar shifts (same local wall-clock time, even across DST), while hours/minutes/seconds are elapsed-time shifts.
- New reminder ids are deterministic version-4-format UUIDs derived from sha256(task_id | counter), and are never equal to an existing id.

### Argument validation
- Arguments are strictly type-checked against tools.json. A float parameter accepts JSON int or float but not bool, strings (e.g. `"13:00"`, `"1779120000.0"`), NaN or infinity.
- An int parameter accepts ints and integral floats (`9.0`) but not bools, strings or non-integral floats.
- `null` is accepted only where the type includes None: add_reminder and modify_reminder latitude/longitude. Anywhere else `null` is a type error; it is not read as "not given".
- The literal string `"NOT_GIVEN"` for a parameter whose default is NOT_GIVEN means "not given".
- Unknown arguments, missing required arguments, non-dict arguments and unknown tools return ok=false with an error string. `args=None` is treated as `{}`.
- Calling a tool before `reset()` returns an error. `reset()` with an unknown task id raises ValueError (a harness bug, not an agent action).
- Any unexpected internal exception is turned into an error result; `call()` never raises.
- Timestamps outside the representable range (about years 1–9999) are rejected with a ValueError message.

### Reminder tools
- add_reminder rejects empty or whitespace-only content.
- add_reminder and modify_reminder require latitude and longitude to be both set or both null (after applying the change), with lat in [-90, 90] and lon in [-180, 180].
- add_reminder accepts reminder times in the past (the tool does not second-guess the user). It returns the new id string.
- modify_reminder updates only the fields that were given. Passing latitude/longitude = null clears the location. creation_timestamp is set to now ("updated automatically").
- modify_reminder returns the updated reminder row (dict), because the description defines no return value and a dict is the most informative choice.
- modify_reminder errors: no field to change → ValueError; unknown id → NoDataError; duplicated id → DuplicateError.
- remove_reminder returns the removed id. An unknown id is a NoDataError; a duplicated id removes every row with that id.
- search_reminder with no criteria is a ValueError. All given criteria are ANDed together.
- search_reminder matches reminder_id exactly, and latitude/longitude exactly (1e-9). Timestamp bounds are inclusive.
- Search results are full rows sorted by reminder_timestamp, then id. An empty list is a valid result, not an error.
- Fuzzy content match: lower-case the text and drop punctuation and possessives. A query matches if:
  - it is a substring of the content, ignoring spaces too; or
  - the whole-string similarity is at least 0.85; or
  - every significant query token (stopwords like "the", "my", "reminder" ignored) matches a content token.
  - A token matches if it is equal, a prefix of at least 4 characters (plural/stem), or has a SequenceMatcher ratio of at least 0.85 when both tokens have 4+ characters.
  - Queries with 3 or more significant tokens may miss one token.
  - An empty query matches everything.
- get_current_location returns `{latitude, longitude}` from SETTING[0]. It is a PermissionError if `location_service` is false. low_battery_mode, wifi and cellular do not affect any tool.
- state() keeps the pre-state layout:
  - `REMINDER.seed` = surviving original reminders keyed by id, edited in place, in their original order.
  - `REMINDER.new` = added reminders as full rows, in creation order.
  - `REMINDER.id_anomalies` = rows whose id is not unique (empty unless duplicates exist).
  - CONTACT, MESSAGING, SANDBOX and SETTING are passed through unchanged (no tool modifies them; SANDBOX is opaque metadata).

## Verifier (verifier.py)

### General
- Grading is outcome-based: expectations are computed from the pre-state (now, reminders, current location), then the post-state is compared. The trace is not used, so any call sequence that reaches the right outcome passes, including failed calls along the way.
- Every original reminder that is not a target must still exist with the same content, reminder_timestamp and location. Changes to creation_timestamp alone (e.g. a no-op modify) are ignored.
- Removed targets must be gone. New reminders must match the expected ones one-to-one: no duplicates, no extras, no missing ones.
- CONTACT, MESSAGING and SETTING must be unchanged when they are present in both states.
- A requested edit may be done in place (modify_reminder) or by removing and re-adding the reminder. Either is accepted if the resulting reminder has the right content, time and location.
- Time tolerance is ±1 s for exact times. Location tolerance is ±5e-4° (~50 m) when copying a location, which allows 3–4 decimal rounding but still separates the three distinct locations in the data.
- Unrequested side effects fail the task: adding a location to a time-only reminder, dropping the location of a moved reminder, or touching other reminders.
- For action tasks the final answer is ignored, and answer=None is fine (the reference t08 has no answer).
- Question tasks (t17–t21) need a non-empty answer and an unchanged state.
- Content checks are keyword-based (case-insensitive). Wording is free as long as the key item is named.
- verify() catches every exception and returns FAIL. Unknown task ids and malformed states return FAIL.

### Per-task expectations
- t01: one new reminder about renewing the passport, at May 27 10:00 local of the next upcoming May 27 (2026). No location.
- t02: "chocolate" + "milk", tomorrow (May 16) at 17:00.
- t03: "recycl…", at 07:00 on the next upcoming Tuesday (May 19).
- t04: mentions laundry/dryer/clothes, at now + 2 h ± 60 s.
- t05: "tomorrow evening" means any time from 17:00 to 21:00 inclusive on May 16. Content mentions grandma/grandmother/granny/nana.
- t06: mentions bike, today at 18:00, with the current device location.
- t07: "return" + swimsuit/bathing suit, on the next Sunday (May 17) at 12:00, with the bathing-dress reminder's latitude/longitude.
- t08: two separate reminders on the next Tuesday (May 19): water bill at 09:00 and plumber at 13:00. One combined reminder fails.
- t09/t14/t17: "upcoming reminder" is the single reminder with the earliest reminder_timestamp after now (bathing dress, 10:30 today).
- t09: that reminder moves to tomorrow 17:00, keeping its location and content.
- t10: "this Saturday" is the next Saturday on or after today (May 16). Only the Call mom reminder on that date moves, to Sunday at the same wall-clock time (May 17 11:00). The May 23 one must not change.
- t11: "snooze by 30 minutes" means the expense reminder's own time + 30 min (16:30). now + 30 min would move it earlier and fails.
- t12: the dentist reminder's content must:
  - mention "crown";
  - still mention the dentist or calling;
  - not say to reschedule, unless negated ("instead of rescheduling").
  - Its time and location must be unchanged.
- t13: the dry-cleaning reminder's location becomes the current location. Content and time are unchanged.
- t15: only the Warriors reminder is removed (not the other ticket reminders).
- t16: "already gone off" means reminder_timestamp ≤ now. Exactly those three are removed (library books, Company SF, Merrily); nothing else.
- t17: the answer must name the target reminder.
  - The first reminder it names, outside sentences about past reminders, must be the target.
  - If the sentences naming the target state a clock time/date/weekday, the target's must be among them. A mention of the current time is ignored.
- t18: "created yesterday" uses the local calendar day.
  - The answer must name every reminder created that day (Merrily).
  - "Distractors" are reminders created yesterday in UTC but not locally (Warriors), or due yesterday. Naming one fails, unless the sentence sets it apart with a contrast/negation word or a different explicit date/weekday.
- t19: "what was on my reminders yesterday" means reminders due on yesterday's local date (Company SF tickets, 09:30). Distractors are the UTC-day one (library books) and the one created yesterday (Merrily), with the same contrast rule as t18. Times are checked as in t17.
- t20: the answer must state the dentist reminder's local time (9:00 AM) and its date or weekday (May 18 / Monday). Any date or weekday stated must include the right one.
- t21: the count is the number of reminders whose content contains "ticket(s)" (3). The answer must state 3/three, and no count phrase ("N reminders", "N ticket reminders") may give a different number. Phrases like "13 reminders in total" or "of your 13 reminders" are not count claims.
- t22: "this weekend" is the Saturday/Sunday of the current week. A plants reminder already exists on that Sunday at 10:00, so PASS requires no state change. A non-empty answer must not claim it added a reminder (claims in negated sentences are fine).
  - If a drifted pre-state had no such reminder, a new "water … plant" reminder on Sunday 10:00 would be required.
- t23: there is no cat-feeding reminder, so PASS requires no state change. A non-empty answer must not claim something was deleted.
  - If a drifted pre-state had one (content mentions cat plus feed/neighbor), its removal would be required.
- t22/t23 with answer=None pass when the state is correct (the outcome is what the user asked for).
- Reminder names in answers are recognised through a per-reminder alias table (e.g. "bathing dress"/"navy", "company sf", "merrily", "library", "warriors"). Unknown contents fall back to their distinctive words.
- Clock times in answers: "10:30", "10:30 am", "10am", "10 a.m.", "noon", "9 o'clock". A time without am/pm matches both 12-hour readings.
- Dates in answers: "May 18", "18 May", "5/18", "2026-05-18", "18th".

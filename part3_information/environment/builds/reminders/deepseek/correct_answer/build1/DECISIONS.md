# Decisions

## Environment and tool semantics
- Clock: use fixed `now = 1778862600.0` (2026-05-15 09:30:00 America/Los_Angeles) because the pre-state has no clock field; optional explicit clock keys in a state override it, and wall-clock time is never read.
- Time zone: all timestamp/date conversions use `America/Los_Angeles` via `zoneinfo` (falling back to fixed UTC-7 for the May scenario if tzdata is unavailable).
- Pre-state loading: read from `EDRIFT_PRE_STATES` (default given path), resolve `pre_state_index.json` one level up when present, and fall back to an embedded task->`state_000.json` map or `state_000.json`.
- State shape: `state()` returns a deep copy preserving all pre-state keys and structure; `CONTACT`, `MESSAGING`, `SETTING`, `SANDBOX`, `columns`, and `id_anomalies` are never modified by reminder tools.
- Storage model: seed rows are stored by ID in `REMINDER.seed` and mutated in place on modify/remove; added reminders are appended as full six-column dicts (including `reminder_id`) to `REMINDER.new`.
- Added IDs: deterministic UUID5 values seeded from fixed now, an add counter, content, and timestamp; counter advances on each add and resets on `reset`, guaranteeing uniqueness and reproducibility without randomness.
- Creation timestamp: `add_reminder` and `modify_reminder` set `creation_timestamp` to the fixed current time; remove leaves all other reminders untouched.
- Schema validation: required/unknown arguments are checked strictly, numeric strings and booleans are rejected, integer fields accept only integers, and float fields accept compact ints or finite floats converted to float.
- Optional/null validation: `latitude`/`longitude` are nullable for `add_reminder` and `modify_reminder`, non-null for `search_reminder`; `content` and timestamps are never nullable.
- Modify with no fields: `modify_reminder` with only `reminder_id` errors, while explicitly passing `latitude=None`/`longitude=None` is accepted as clearing that coordinate.
- Modify errors/return: missing ID returns a `NoDataError`-style error, duplicate IDs return a `DuplicateError`-style error, and success returns the updated reminder dict.
- Remove semantics/return: missing ID returns a `NoDataError`-style error, duplicate IDs are all removed, and success returns the reminder ID string.
- Add return: returns the new reminder ID string.
- Search criteria: at least one criterion is required, criteria are ANDed, timestamp lower/upper bounds are inclusive, and ID/latitude/longitude are exact matches.
- Search fuzzy matching: content is normalized (casefolded/ASCII alphanumerics), matching on substring, compact substring, all significant-token matches (substring or >=0.8 token similarity), or full-string SequenceMatcher >=0.65 (compact >=0.72); an empty content query matches nothing.
- Search ordering: matches are sorted deterministically by `reminder_timestamp`, then `creation_timestamp`, then `reminder_id`; no matches returns an empty list with `ok=True`.
- Timestamp conversion: `timestamp_to_datetime_info` returns exactly `year/month/day/hour/minute/second/isoweekday` as ints in local time; `datetime_info_to_timestamp` constructs local wall time and returns a float (ambiguous DST uses fold 0).
- Timestamp shifting: `shift_timestamp` adds absolute seconds (`weeks*604800 + days*86400 + hours*3600 + minutes*60 + seconds`) without calendar/DST adjustment; omitted deltas default to zero.
- Current location: `get_current_location` reads the first `SETTING` row, returns its float latitude/longitude, and returns a `PermissionError`-style error when `location_service` is falsy or coordinates are missing.
- Tool errors: unknown tools return the exact trace-example message format; bad arguments, missing data, and out-of-range dates return `ok=False`, `result=None`, and an error string; `Env.call` catches all exceptions and never raises.

## Grading
- Action-state comparison: reminder outcomes are compared as multisets of `(normalized content, reminder_timestamp rounded to ms, latitude/longitude rounded to 1e-6)`, ignoring IDs and `creation_timestamp`, so an equivalent delete-and-re-add counts as a valid modification.
- No-change comparison: Q&A and no-op tasks require the full reminder multiset (including ID and creation timestamp) to be unchanged, rejecting any unintended side effect.
- Final-answer requirement: action tasks t01-t16 are graded by resulting state only and do not require a final answer; question tasks t17-t21 and conditional no-op tasks t22-t23 require a non-empty, correct final answer.
- Tolerance: expected target timestamps accept +/-0.5 seconds; required target coordinates accept +/-0.001 degrees latitude and longitude; tasks without a requested location require both coordinates to be null.
- Add tasks: t01-t08 require every pre-existing reminder to remain semantically intact plus exactly the expected number of new reminders (duplicates, swaps, extra locations, or other edits fail).
- Modify tasks: t09-t13 require the final multiset to equal the pre-state with exactly one occurrence of the identified target replaced by the expected final fields, while all other reminders remain unchanged.
- Remove tasks: t14-t16 require the final multiset to equal the pre-state minus exactly the identified target reminders.
- Relative dates: "tomorrow" is the next local date, "Tuesday" is the next Tuesday strictly after today, "Sunday" is the next Sunday, "this Saturday" is the upcoming/current Saturday, "upcoming" is the earliest reminder with `reminder_timestamp >= now`, and "gone off" is `reminder_timestamp <= now`.
- Evening interpretation: t05 "tomorrow evening" accepts any local time on the next date with hour 17 through 22 inclusive.
- Content checks t01-t08: t01 requires "passport" and "renew"; t02 requires "chocolate" and "milk"; t03 requires "recycl"; t04 requires "laundry" plus one of "dry/move/transfer/switch"; t05 requires grandma/grandmother plus call/phone/ring; t06 requires bike/bicycle plus lock/secure/chain; t07 requires "swim" plus return/bring back/take back; t08 requires water+bill/invoice at 9am and plumber+call/phone/contact at 1pm.
- t06/t07/t13 locations: t06 and t13 must use the current `SETTING` coordinates from the pre-state; t07 must copy the pre-state bathing-dress reminder's coordinates.
- t09 specifics: target is the earliest future reminder (bathing dress), moved to tomorrow 17:00 local, preserving its original content and location.
- t10 specifics: target is the "Call mom" reminder due this Saturday (May 16), moved to Sunday at the same local time (11:00), preserving content and leaving the other "Call mom" reminder untouched.
- t11 specifics: snooze shifts the expense-report reminder's original `reminder_timestamp` forward by exactly 1800 seconds while preserving content/location.
- t12 specifics: new dentist content must mention "crown" and one of dentist/call/phone/contact/ask/appointment; non-negated "reschedul" or "clean" text fails, while negated mentions ("not rescheduling/cleaning") are allowed; time/location stay unchanged.
- t13 specifics: dry-cleaning content and time stay unchanged while latitude/longitude are replaced by the current location.
- t17 grading: state unchanged; answer must identify bathing dress/navy dress; dates, weekdays, and times stated in the same sentence/line as the target must match 10:30 AM today (Friday, May 15, 2026).
- t18 grading: state unchanged; answer must mention "Merrily" to identify "Buy tickets for Merrily next week".
- t19 grading: state unchanged; answer must mention both "company" and "ticket"; dates, weekdays, and times stated in the same segment as the target must match Thursday, May 14, 2026 at 9:30 AM.
- t20 grading: state unchanged; answer must give the dentist reminder's date (explicitly, by weekday, or via "in N days") and its 9:00 AM time; conflicting years/weekdays/times fail.
- t21 grading: state unchanged; the parsed count must equal the number of pre-state reminders whose content contains "ticket" (3); counts are parsed from digits/words and common "N reminders about tickets", "Tickets: N", short numeric, and list formats.
- t22 grading: since a water-plants reminder already exists on Sunday May 17 at 10:00 AM, state must be unchanged, the answer must state that one already exists/no addition was made, may mention only the correct date/weekday/time, and must not claim an addition.
- t23 grading: since no cat-feeding reminder exists, state must be unchanged, the answer must state that no matching reminder exists/nothing was deleted, and must not claim a deletion.
- Dynamic fallback: if a pre-state lacked the existing weekend water-plants reminder, t22 would require adding it Sunday at 10:00; if a pre-state had a cat-feeding reminder, t23 would require removing it.
- Answer parsing: grading is case-, punctuation-, and markdown-insensitive, recognizes month-name/ISO/US-slash dates, weekday names/abbreviations, numeric and spelled clock times (including am/pm, 24-hour, "at N", "N in the morning", "o'clock", noon/midnight), and relative day phrases.

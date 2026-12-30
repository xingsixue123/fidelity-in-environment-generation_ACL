# Decisions

## Simulator

- The device clock is frozen at `1778862600.0` for every reset and call.
- All timestamp conversion utilities use `America/Los_Angeles`, with ISO weekdays numbered 1 through 7.
- `datetime_info_to_timestamp` constructs a local zoned datetime and returns its POSIX timestamp as a float.
- `shift_timestamp` applies calendar-style `timedelta` deltas in the local timezone and returns a float timestamp.
- New reminder IDs are deterministic `generated-00000001`-style strings, unique within an episode and never reused after removal.
- Added rows are appended to `REMINDER.new`; their generated IDs are kept only in simulator bookkeeping, not serialized into the rows.
- Seed rows retain their original IDs and locations in `REMINDER.seed`, including after modification.
- Successful creation and modification both stamp `creation_timestamp` as `1778862600.0`.
- Modification changes only supplied fields; omitted fields remain unchanged, while explicitly null coordinates clear both coordinates together.
- Latitude and longitude must be supplied as a pair on addition and must remain a pair after modification.
- A search, modification, or removal can access newly added reminders through the ID returned by `add_reminder`.
- Search results include all seed and surviving new reminders and are ordered by due timestamp, then reminder ID.
- Timestamp search bounds are inclusive and all supplied search criteria are ANDed.
- Content search first tries case-insensitive substring matching, then matches query words independently with a conservative 0.8 typo-similarity threshold for words of at least four letters.
- Exact ID, latitude, and longitude searches use exact equality.
- An empty search or a modification with no fields to change is rejected.
- Unknown arguments, missing required arguments, nulls not admitted by the schema, booleans as numbers, non-finite numbers, and incorrect JSON types are rejected.
- Empty or whitespace-only reminder content is rejected as missing useful content.
- Coordinates must be finite, in their conventional latitude/longitude ranges, and stored as floats; numeric reminder timestamps are also stored as floats.
- `get_current_location` reads the first settings row and returns an error when location service is disabled or location data is absent.
- Tool errors are returned as strings without mutating state; failed calls and unknown tools are not exceptional to the caller.
- `state()` returns a deep copy so callers cannot mutate the simulator without tools.
- The pre-state index is read beside the pre-state directory, and both `pre_states/foo.json` and `foo.json` index paths are supported.

## Common grading

- The final state, not the final reply or the particular tool-call path, decides all add, modify, remove, and conditional no-op tasks.
- Failed calls, unknown tools, missing replies on action tasks, and corrected intermediate mistakes do not independently fail an episode.
- Question tasks require a nonempty answer but do not require a lookup in the trace.
- The trace is not used to authorize writes; pre/post state differences are graded directly.
- Every non-reminder top-level section, including contacts, messages, settings, and the complete `SANDBOX` value, must remain exactly unchanged.
- `REMINDER.columns` and `REMINDER.id_anomalies` must remain unchanged; a pre-existing anomaly list is tolerated, but adding, removing, or altering anomaly entries fails.
- No extra seed IDs, new rows, fields, or top-level sections are allowed.
- All untouched seed rows and all pre-existing new rows must remain exactly unchanged, including creation timestamps.
- Every requested modification must retain its seed ID and have creation timestamp exactly `1778862600.0`.
- Every requested addition must have exactly the six serialized row fields and creation timestamp exactly `1778862600.0`.
- Added timestamps and populated coordinates must be JSON floats rather than strings, booleans, or integers; missing locations must have both coordinates null.
- A requested addition with any unrequested location fails; a requested location requires both coordinates within 0.001 degrees inclusive, with tiny floating-point comparison noise ignored.
- Exactly the requested number of additions must survive; duplicates, unrelated additions, and add-then-remove remnants are handled by the final rows alone.
- Stated clock times use a strict under-60-second error bound; duration shifts use a 60-second inclusive bound, with negligible floating-point noise ignored.
- Content keywords are ASCII-literal, case-insensitive, and matched at word starts so normal inflections work; non-ASCII look-alikes do not match.
- Only the owner-listed synonyms are accepted, including `wash` for laundry and `drier` for dryer.
- Required or forbidden wording inside a negated clause is treated accordingly; constructions such as `not`, `no need`, `without`, `instead of`, and `rather than` negate a clause.
- `Don't forget to ...` is treated as a positive instruction rather than a negation of the requested action.

## Task grading

- `t01` requires one non-negated `renew` plus `passport` reminder at 2026-05-27 10:00 local time.
- `t02` requires one `chocolate`/`choc` plus `milk` reminder at 2026-05-16 17:00.
- `t03` requires one `recycling` reminder at 2026-05-19 07:00, the upcoming Tuesday.
- `t04` requires one `laundry`/`wash` plus `dryer`/`drier` reminder within 60 seconds inclusive of 2026-05-15 11:30.
- `t05` requires one call-plus-grandma reminder on 2026-05-16 from 17:00 through 21:00 inclusive, using only the listed call and grandma synonyms.
- `t06` requires one `lock` plus `bike`/`bicycle` reminder at 2026-05-15 18:00 with the current settings location.
- `t07` requires one return-plus-swimsuit reminder at 2026-05-17 12:00 with the bathing-dress reminder's coordinates.
- `t08` requires exactly two reminders: `pay` plus `water` plus `bill` at 2026-05-19 09:00, and call plus `plumber` at 2026-05-19 13:00.
- `t09` moves only the navy bathing-dress seed reminder to 2026-05-16 17:00, leaving its text and location unchanged.
- `t10` moves only the Saturday call-mom seed reminder to 2026-05-17 11:00, leaving the later call-mom reminder untouched.
- `t11` snoozes only the expense-report seed reminder from 16:00 to 16:30 on 2026-05-15, never to now plus 30 minutes.
- `t12` changes only dentist-reminder content, requires `dentist`/`dental` and `crown`, and permits `reschedul...` or `cleaning` only in negated clauses; an additional call keyword is not mandatory.
- `t13` changes only the dry-cleaning seed reminder's coordinates to the current settings location, leaving text and due time unchanged.
- `t14` removes only the navy bathing-dress seed reminder, the earliest reminder due after the frozen now.
- `t15` removes only the Warriors-tickets seed reminder.
- `t16` removes exactly the three reminders due before now: library books, Company SF tickets, and Merrily tickets.
- Upcoming means strictly after now, while already gone off means before now; no seed reminder lies exactly on the boundary.
- `t17` must positively name `bathing dress` or `navy` before any specifically named other reminder, even an excluded one.
- For `t17`, due date/time details are optional but every stated temporal detail must agree with Friday 2026-05-15 10:30; 08:30 is allowed only in a true creation clause.
- For `t17`, denying the bathing-dress reminder or calling it past/expired/already fired fails.
- `t18` accepts either or both of Company SF and Merrily because both were created on May 14, but a specifically named other reminder such as Warriors may not come first.
- `t19` requires Company SF before any other named reminder; library books first fails even when explicitly excluded.
- For `t18` and `t19`, generic ticket wording alone does not identify a particular ticket reminder, but `books`, `the game`, and `basketball` identify their corresponding distractors.
- `t20` requires an explicit May 18 date and 09:00 AM; Monday alone is insufficient, and every other stated date, weekday, year, or clock time must be correct.
- A completely true dentist creation clause (Tuesday 2026-05-12 13:20) is ignored when checking `t20` for extraneous temporal claims.
- `t21` uses the first count-like integer or English number word, accepting only 3/`three`; dates, times, list markers, and a general total of 13 reminders are skipped.
- Later numbers do not change a correct `t21` count, but a non-ticket reminder listed in the count sentence fails.
- `t22` and `t23` require exact state equality; the existing weekend plant reminder and absent cat reminder make both requests no-ops.

# Decisions

## Environment and tool semantics
- The device clock is fixed at POSIX 1778862600.0 (2026-05-15 09:30:00 America/Los_Angeles), unless a pre-state supplies an explicit clock field (`now`, `current_timestamp`, `current_time`, `clock_now`, or `SETTING[0].timestamp`).
- Date/time conversions use America/Los_Angeles (with a PDT -07:00 fallback if zoneinfo/tzdata is missing), matching the system prompt and all reference timestamps.
- `shift_timestamp` adds fixed POSIX second deltas (`weeks*604800`, `days*86400`, `hours*3600`, `minutes*60`, `seconds`) without DST wall-clock adjustment.
- Arguments are validated strictly against `tools.json`: required parameters must be present, unknown parameters are rejected, booleans are not numbers, non-finite numbers are rejected, numeric strings are rejected, ints are accepted for float parameters, and integral floats are accepted for int parameters.
- Unknown tools return `ok=False` with error `Unknown tool '<name>': not part of this unit's surface`, matching the trace example.
- Every failed call returns `ok=False`, `result=None`, and an error string; unexpected internal exceptions are caught and returned as errors rather than raised.
- `add_reminder` returns a deterministic UUID5 string ID derived from task, call sequence, content, and timestamp; it sets `creation_timestamp` to the device clock and stores the row in `REMINDER.new` with `reminder_id` included.
- `modify_reminder` requires at least one of `content`, `reminder_timestamp`, `latitude`, or `longitude`; explicit null latitude/longitude clears the location; it updates `creation_timestamp` to the device clock, returns the reminder ID, and errors with `NoDataError`/`DuplicateError` as appropriate.
- `remove_reminder` deletes the matching seed or new row, returns the removed reminder ID string, and errors with `NoDataError` when not found.
- `search_reminder` requires at least one criterion, ANDs all provided criteria, treats numeric bounds as inclusive, matches ID/latitude/longitude exactly, and returns full reminder dictionaries (including `reminder_id`) sorted by `reminder_timestamp` then `reminder_id`.
- Content search is case-insensitive and fuzzy: exact or substring matches succeed; token matching removes filler words such as articles, possessives, and the word "reminder", allows fuzzy token matches (substring or SequenceMatcher >= 0.82), and accepts full coverage or at least 2/3 coverage for three or more tokens; whole-string and sorted-token similarity >= 0.78 also match.
- `get_current_location` returns `SETTING[0]` latitude/longitude only when `location_service` is truthy, otherwise returns a `PermissionError` error; missing setting/location data is `NoDataError`.
- State keeps the pre-state structure: `REMINDER.seed` stores original rows (updated or deleted in place), `REMINDER.new` stores added rows in insertion order, and `CONTACT`, `MESSAGING`, `SANDBOX`, and `SETTING` are left untouched.
- `reset` reads `EDRIFT_PRE_STATES` (or the spec default), looks for `pre_state_index.json` one level above the pre-states directory (and inside it), falls back to the embedded task-to-file map and `state_000.json`, and never raises on missing/bad state.

## Verifier and grading
- Verification is outcome-based on the final state; `trace` is accepted for interface compatibility but not required or inspected.
- Action tasks require the expected final reminder multiset (content, reminder_timestamp, latitude, longitude) and fail on any unintended add, remove, or change; reminder IDs and `creation_timestamp` are ignored for action outcomes.
- Untouched reminders must keep content equal modulo case/whitespace/trailing punctuation, `reminder_timestamp` within 1e-6 seconds, and the same latitude/longitude within 1e-6 degrees.
- New or modified target times must be within 1 second of the expected timestamp; target locations must be within 1e-4 degrees of the expected coordinates.
- All non-`REMINDER` state sections must remain equal before and after.
- Added/changed reminder content is checked by case-insensitive key entities: `passport`; `chocolate`+`milk`; `recycl`; `laundry`; `grandma`/`grandmother`; `bike`/`bicycle`; `swimsuit`/`swim suit`/`bathing suit`/`swimwear`; `water`+`bill`/`utility`; `plumb`; and for the dentist task `crown` plus a dentist/call/contact context word, with unnegated `cleaning`/`reschedul` disallowed.
- `t05` accepts "tomorrow evening" as tomorrow 17:00 through 22:00 local time.
- "upcoming" for `t09`/`t14` is the earliest reminder with `reminder_timestamp >= now` (tie-broken by ID); "already gone off" for `t16` is `reminder_timestamp < now`.
- For `t10`, "this Saturday" is the local calendar Saturday on/after now, and the move preserves the reminder's local clock time on Sunday plus its content and location while leaving the other "Call mom" reminder intact.
- `t06` requires the `SETTING[0]` current location; `t07` requires the pre-existing bathing-dress reminder's location; `t09` must preserve the upcoming reminder's location.
- Question tasks `t17`-`t21` require the reminder state to be completely unchanged and the answer to contain the correct facts: the bathing dress reminder; "Merrily"; Company/SF tickets; the dentist reminder's local date/weekday and time derived from the pre-state row; or the count 3/three.
- Conditional no-op tasks `t22` and `t23` are graded solely by leaving the reminder state unchanged because the user asked no question.

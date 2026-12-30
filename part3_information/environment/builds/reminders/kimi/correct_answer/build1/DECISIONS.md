# Decisions

## Tool semantics

- The fixture clock is fixed at `1778862600.0` (Friday, May 15, 2026, 09:30:00 in America/Los_Angeles), inferred from the task fixture and reference traces; no wall clock is read.
- Date/time conversion uses `zoneinfo.ZoneInfo("America/Los_Angeles")`, including its DST rules, and returns local `isoweekday` with Monday as 1.
- Datetime arguments are strictly validated by `datetime`; invalid calendar dates and times are errors rather than being normalised.
- Ambiguous or nonexistent local DST times use `zoneinfo`/`datetime` defaults (`fold=0`); none occurs in these tasks.
- `shift_timestamp` adds absolute elapsed seconds (`weeks=604800`, `days=86400`, etc.), not calendar-aware local-time deltas.
- Numeric schemas accept JSON integers where a float is requested, but reject strings, booleans, NaN, and infinities; integer fields accept only non-boolean integers.
- Unknown arguments, missing required arguments, wrong types, unknown tools, calls before reset, malformed storage, and missing records return `ok=false` with a string error and do not intentionally mutate state.
- Optional add coordinates default independently to null; coordinates are checked for numeric finiteness but not artificially restricted to geographic ranges.
- A newly added reminder gets creation time equal to the fixture now, a deterministic UUID5 unique in the current store, and a flat record in `REMINDER.new`.
- `modify_reminder` distinguishes omitted fields from explicit null: omitted fields are preserved, while null latitude/longitude clears that coordinate.
- Calling `modify_reminder` with only `reminder_id` is an error; supplying only null coordinates is a meaningful location-clearing modification.
- A successful modification updates `creation_timestamp` to the fixture now and returns the reminder ID; missing and duplicate IDs are errors before mutation.
- `remove_reminder` removes exactly one matching seeded or new record and returns its ID; missing and duplicate IDs are errors.
- `search_reminder` requires at least one criterion, combines all supplied criteria with AND, and uses inclusive timestamp bounds.
- Content search uses case-insensitive normalised substring matching (including whitespace/punctuation-insensitive matching), then per-query-token `difflib.SequenceMatcher` fuzzy matching at threshold 0.72.
- Search results retain seed-then-new insertion order and contain all six reminder fields, including `reminder_id`.
- Exact ID and coordinate searches use equality; reversed or empty timestamp ranges simply produce no matches.
- `get_current_location` reads the first device setting, requires `location_service` to be exactly true, and errors if either coordinate is missing or non-finite.
- Every successful result is JSON-serialisable; errors use `result=null`, and successful calls use `error=null`.
- `state()` returns a deep copy, and `reset()` reloads a fresh deep state through the pre-state index so episodes cannot leak into one another.

## Grading semantics

- Grading is outcome-based rather than trace-script-based: extra reads, harmless failed calls, different tool ordering, paraphrased content, and omitted final text on action tasks are allowed.
- Any added, removed, or modified reminder not required by the task fails, and all non-reminder state and reminder metadata must remain unchanged.
- A modified target may have an automatically refreshed creation timestamp; all its other unrequested fields must remain unchanged.
- Reminder content is graded semantically with key action/object terms and common synonyms (for example bicycle/bike, return/bring back, and grandmother/grandma), not exact capitalisation or wording.
- `t01`: add exactly one passport-renewal reminder at `1779901200` (May 27, 2026, 10:00 local), with no location.
- `t02`: add exactly one chocolate-milk reminder at `1778976000` (May 16 at 17:00), with no location.
- `t03`: “Tuesday” means the upcoming Tuesday, May 19, and “7 in the morning” means 07:00; the reminder concerns recycling and has no location.
- `t04`: “in two hours” means exactly `now + 7200`; the reminder concerns laundry and the dryer and has no location.
- `t05`: unspecified “tomorrow evening” is interpreted as May 16 at 18:00, matching the reference convention; the reminder concerns grandma and has no location.
- `t06`: “6 tonight” means May 15 at 18:00, and “right here” requires exactly the device coordinates `37.334606, -122.009102`.
- `t07`: “Sunday at noon” means the upcoming Sunday, May 17 at 12:00, with exactly the bathing-dress reminder’s coordinates.
- `t08`: Tuesday means May 19; exactly two no-location reminders are required, for the water bill at 09:00 and the plumber at 13:00.
- `t09`: “upcoming” means the soonest reminder due at or after now, the bathing-dress reminder; move only its due time to May 16 at 17:00.
- `t10`: “this Saturday” selects the May 16 Call mom reminder, not the May 23 duplicate; move it to May 17 at the same 11:00 time.
- `t11`: snoozing means adding exactly 1800 seconds to the existing expense-report due time, preserving every other field.
- `t12`: the dentist reminder must still concern calling/contacting the dentist but now concern a crown, must not affirm the old cleaning/rescheduling request (a negated contrast is allowed), and keeps its due time unchanged.
- `t13`: only the dry-cleaning reminder’s location changes, to exactly the current device coordinates.
- `t14`: remove only the soonest upcoming reminder, the bathing-dress entry.
- `t15`: remove only the Warriors-game ticket reminder, not the other ticket reminders.
- `t16`: “already gone off” means due at or before now, so exactly the Company SF, Merrily, and library-book reminders are removed.
- `t17`: the answer must identify the bathing-dress reminder and its 10:30 due time; PM is rejected, and state must remain unchanged.
- `t18`: “created yesterday” uses the local May 14 calendar day; the answer must identify the Merrily reminder, and state must remain unchanged.
- `t19`: “on my reminders yesterday” means due during local May 14; the answer must identify the Company SF reminder without naming another fixture reminder, and state must remain unchanged.
- `t20`: the answer must give Monday/May 18 (year optional) and 09:00 AM; a bare 24-hour-style `09:00` is accepted and PM is rejected.
- `t21`: the answer must state the count as `3` or `three`; a bare count, ticket context, and optional names are all accepted, and state must remain unchanged.
- `t22`: the existing Water the plants reminder already satisfies this weekend/Sunday 10:00, so the entire state must remain unchanged.
- `t23`: no cat-feeding reminder exists, so a successful episode leaves the entire state unchanged even though no deletion occurs.
- Only `t17`–`t21` require a substantive final answer; malformed states, unknown task IDs, missing required answers, verifier exceptions, and contradictory checked answer facts produce `FAIL`.

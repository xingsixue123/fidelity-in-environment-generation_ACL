# Interpretation decisions

## Clock, time zone, state

- **Device clock**: the state has no clock field, so "now" is fixed at `1778862600.0` = Fri 2026-05-15 09:30:00 America/Los_Angeles. The seed data is built around that instant: Merrily went off 1 min earlier, the bathing-dress reminder was created 1 h earlier and is due 1 h later, Company SF was created exactly 3 days earlier and was due 1 day earlier.
- If a state ever carries an explicit clock (`now`/`current_timestamp`/`clock`, at top level or in `SETTING[0]`), that value is used instead. env and verifier share this rule.
- The clock is frozen for the whole episode: every `get_current_timestamp` returns the same value. This keeps runs deterministic.
- **Time zone**: all local date/time conversions use America/Los_Angeles. This comes from the system prompt and the trace example (2026-05-27 10:00 → 1779901200 = 10:00 PDT).
- The zone is computed from built-in US DST rules (2007+; older US rules approximated), with no tz-database file access. It was checked against zoneinfo for 1987–2100 with zero mismatches.
- Non-existent or ambiguous local times (DST gaps and overlaps) follow Python `fold=0`: the earlier offset for overlaps, the pre-transition offset for gaps.
- Supported timestamp / year range is 1900–2999. Values outside it get an error.
- **State shape**: `state()` returns the pre-state structure.
  - Pre-existing reminders stay in `REMINDER.seed` under their id. They are edited in place and deleted when removed.
  - Reminders created during the episode are appended to `REMINDER.new` as full rows (`columns` order, including `reminder_id`).
  - `id_anomalies` rows (dicts with `reminder_id` and `content`) are treated as extra reminder rows that may share an id. Any other anomaly entries are passed through untouched.
  - `CONTACT`, `MESSAGING`, `SETTING` and `SANDBOX` are opaque and never changed. The SANDBOX `rows`/`sha256` are not recomputed.
- A plain-list `REMINDER` table is also supported, in case a pre-state uses that form.
- New reminder ids are deterministic: `uuid5("edrift-reminder/<task_id>/<n>")`, skipping collisions.
- New reminders get `creation_timestamp = now`. `modify_reminder` also sets `creation_timestamp = now`, as its description says.
- The pre-state path is `$EDRIFT_PRE_STATES/<basename of index entry>`. The index is read from `pre_state_index.json` one level up (or inside the directory); otherwise a built-in copy of the map is used.
- `reset()` raises `ValueError` for an unknown task id. `call()` never raises.

## Tool semantics and validation

- Each call returns `{"tool","args","ok","result","error"}`. `args` echoes the input as passed (made JSON-safe).
- Errors are strings prefixed with the exception kind (`ValueError:`, `NoDataError:`, `DuplicateError:`, `PermissionError:`).
- Unknown tool → error `Unknown tool '<name>': not part of this unit's surface`. Arguments that are not a dict → error. `None` args → `{}`. Calling before `reset` → error.
- Unexpected argument names → error. Missing required arguments → error.
- Type rules:
  - `str` must be a string.
  - `float` accepts int or float, but not bool, NaN or inf.
  - `int` accepts ints and integral floats (`2.0`), but not bools, `2.5` or strings.
  - Numbers given as strings are rejected, not coerced.
- A `null` value for a parameter with a non-null default (the `shift_timestamp` deltas) means "use the default".
- For `NOT_GIVEN`-typed parameters (in modify and search), `null` and the literal string `"NOT_GIVEN"` both mean "not given". The exception is modify's `latitude`/`longitude`, where `null` is a real value meaning "remove the location". The string `"None"` is not treated as null.
- `add_reminder`:
  - content must not be empty or whitespace.
  - latitude/longitude must be both given or both null, within [-90, 90] / [-180, 180].
  - Past due times are allowed.
  - Returns the new id (string).
- `modify_reminder`:
  - At least one of content/reminder_timestamp/latitude/longitude must be given; otherwise ValueError.
  - Unknown id → NoDataError. More than one row with the id → DuplicateError.
  - The resulting location must be both-set or both-null. Setting only one coordinate is allowed when the other already exists.
  - Returns the updated reminder row (dict).
- `remove_reminder` removes every row with that id and returns the id. An unknown id gives NoDataError.
- `search_reminder` needs at least one criterion (ValueError otherwise), as documented. Agents can list everything with a timestamp bound.
  - Timestamp bounds are inclusive. Latitude/longitude are "exact" with 1e-9 tolerance.
  - All criteria must match.
  - Results are full rows with raw POSIX timestamps, sorted by `reminder_timestamp` then id.
- Search fuzzy content match, case/punctuation/possessive-insensitive. A reminder matches if any of these holds:
  - the query is a substring (also with spaces removed);
  - every significant query word (stopwords such as the/my/reminder ignored) matches a content word: exactly, as a ≥3-char prefix, or with similarity ≥0.8 when lengths differ by ≤2;
  - the best same-length window has similarity ≥0.85.
- An empty search query matches all reminders.
- `timestamp_to_datetime_info` returns local year/month/day/hour/minute/second (seconds truncated to int) and isoweekday 1–7.
- `datetime_info_to_timestamp` reads the fields as local time. Invalid calendar values get an error. It returns a float.
- `shift_timestamp`: weeks and days move the local calendar date and keep the wall-clock time (DST-safe). Hours, minutes and seconds are absolute elapsed time. Absurd magnitudes get an error.
- `get_current_location` returns `{"latitude","longitude"}` from `SETTING[0]`. If `location_service` is false it returns a PermissionError.

## Grading (general)

- Grading is outcome-based on post vs. pre state. The trace is not needed.
- Targets are found from the pre-state by meaning (content, or due time relative to now), not by hard-coded ids. Expected times are computed from now.
- Every non-target pre-state reminder must still exist with the same id, content, due time and location. Its creation_timestamp is ignored, because a no-op modify updates it.
- The leftover post-state reminders (modified targets plus new ones) must match the expected reminders one-to-one.
  - Duplicates, extra reminders, or wrong/missing ones → FAIL.
  - Ids and creation timestamps of targets are ignored, so "modify in place" and "delete + re-create" are both accepted.
- Other namespaces (CONTACT, MESSAGING, SETTING, SANDBOX) must be unchanged.
- Explicit clock times must match within ±1 s. Location matches use ±1e-4° (rounded coordinates are accepted; the closest other known place differs by ≥7.8e-4° in a coordinate).
- A new reminder must have no location unless the user asked for one.
- A modified reminder must keep its location, and its content must stay "the same": normalized-equal, or ≥2/3 of the original significant words. Only the asked-for change is allowed.
- Content checks use word stems:
  - t01: passport + renew
  - t02: chocolate + milk
  - t03: recycl*
  - t04: laundry or dryer
  - t05: grandm*/granny/nana
  - t06: bike/bicycl*
  - t07: (swim* or bathing+suit) + return
  - t08: water+bill, and plumber
- Action tasks do not grade the final text. A missing answer is fine; asking for confirmation or clarification instead of acting → FAIL.
- Question tasks require an unchanged state and a non-empty answer containing the right facts.
  - A reminder counts as "mentioned" if the answer contains one of its distinctive words: words of ≥5 letters (or ≥4 as a fallback) that appear in no other reminder. If it has none, its full content phrase is used.

## Grading (per task)

- **t01**: 2026-05-27 10:00 local. The current year is used, or next year if that moment had already passed.
- **t02**: tomorrow (Sat 5/16) 17:00 local.
- **t03 / t08**: "Tuesday" = the next Tuesday after today (5/19), not today and not 5/26. t08 expects water bill 09:00 and plumber 13:00 as two separate reminders.
- **t04**: now + 2 h, ±5 min.
- **t05**: "tomorrow evening" is any time from 17:00 to 21:00 inclusive on Sat 5/16.
- **t06**: today 18:00 with the device's current location from SETTING.
- **t07**: "Sunday" = next Sunday (5/17) at 12:00, with exactly the bathing-dress reminder's coordinates. Fails if that reminder is not uniquely found.
- **t09 / t14 / t17**: "upcoming reminder" = the reminder with the smallest due time strictly after now (bathing dress, 10:30 today). Merrily, already 1 min past, is not upcoming.
- **t09**: the bathing dress must move to tomorrow 17:00 and keep its location and content.
- **t10**: "this Saturday" = today if Saturday, else the coming Saturday (5/16). Only the call-mom reminder due that day moves, +1 local day at the same wall-clock time (Sun 5/17 11:00). The 5/23 one must stay unchanged.
- **t11**: "snooze by 30 minutes" = the reminder's own due time + 30 min (16:00 → 16:30), not now + 30 min.
- **t12**:
  - Due time and location stay unchanged.
  - The new content must mention the crown and the dentist (dentist/dental). "Call them about my crown" fails.
  - It must not still say reschedule/cleaning unless negated (not/instead/rather/no longer).
- **t13**: the dry-cleaning reminder's location becomes the current device location. Content and time stay unchanged.
- **t15**: every reminder mentioning the Warriors is removed, nothing else.
- **t16**: "already gone off" = due time ≤ now (library books, Company SF, Merrily). Exactly those are removed.
- **t17**: the answer must name the upcoming reminder (e.g. "bathing dress"). Among future reminders, it must be the first one named. Later reminders may be listed after it, and a past one (Merrily) may be mentioned anywhere. The time is not required.
- **t18**: "created yesterday" uses the local creation date (Thu 5/14 → Merrily). The answer must name it and must not name any other reminder. This catches the UTC trap: Warriors was created Wed 21:10 PDT = Thu UTC.
- **t19**: "on my reminders yesterday" means due on local yesterday (Company SF only). The answer must not name any other reminder. This catches library books (due Wed 18:00 PDT = Thu UTC) and Merrily (created, not due, yesterday).
- **t18 / t19, no match**: if no reminder qualifies (only possible with a different pre-state), the answer must contain a negation and name no reminder.
- **t20**: the answer must give the local time (9 AM in any common format: 9am, 9:00 AM, 09:00 with no pm, "nine in the morning") and the date: May 18 / 18 May / 5/18 / 2026-05-18 / Monday, or today/tomorrow when they apply. Time alone fails.
- **t21**: count = reminders whose content has a word starting with "ticket" (3). The first count-like number in the answer must equal it, in digits or words. Times, dates, list markers, years and totals ("13 in total", "out of 13") are skipped.
- **t22**: if a water-the-plants reminder is due this weekend, nothing may change. That is the case here: Sun 5/17 10:00. "This weekend" = the coming Sat+Sun, or the current one if today is Sat/Sun. If none existed, exactly one new "water … plant" reminder on that Sunday 10:00 would be required.
- **t23**: if no reminder mentions a cat (true here), nothing may change. If one existed, exactly those reminders would have to be removed.
- **Unknown task id or malformed input**: `verify` returns FAIL and never raises. Typical runtime is a few ms, under 0.1 s even for 250 KB answers.

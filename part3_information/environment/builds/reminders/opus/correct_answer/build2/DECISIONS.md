# Interpretation decisions

## Loading and state
- Pre-states come from `$EDRIFT_PRE_STATES` (or the spec default). The task → file map is read from `../pre_state_index.json` next to that directory when it exists; otherwise a copy built into `env.py` is used. Only the file's basename is joined to the directory.
- `reset()` with an unknown task id raises `KeyError`. `call()` never raises.
- `state()` keeps the pre-state layout. `REMINDER.seed` stays a dict keyed by id: edited seed reminders are updated in place and removed ones are deleted. Added reminders are appended to `REMINDER.new` as full rows in `columns` order.
- `REMINDER.id_anomalies` holds extra rows whose ids may duplicate other ids. Entries that are full rows are treated as reminders; any other entries are kept unchanged.
- `CONTACT`, `MESSAGING`, `SETTING` and `SANDBOX` are copied unchanged. No tool can change them, and `SANDBOX.rows`/`sha256` are opaque, so they are not recomputed.
- "Now" is fixed for the whole episode and is taken from the state, never the wall clock. The rule, in order:
  1. an explicit clock field (`now`/`current_timestamp`/`current_time`/`timestamp`/`clock`) at top level, in `SANDBOX` or in `SETTING[0]`;
  2. otherwise 1778862600 (Fri 2026-05-15 09:30 PDT), as long as the latest creation timestamp in the state falls within the 24 h before it;
  3. otherwise the latest creation timestamp rounded up to a 10-minute boundary.

  For the shipped state this gives 09:30, which matches the reference traces. `verifier.py` uses the same rule.
- The time zone is America/Los_Angeles, built from US DST rules in code so no tz database file is read: the 2007+ rule, with the 1987–2006 rule for earlier years.
- Wall-clock times that occur twice (autumn fall-back) resolve to the first occurrence (PDT). Times that don't exist (spring-forward gap) are read with the standard offset, like zoneinfo `fold=0`.
- Valid timestamps are those whose local and UTC dates fall in years 1..9999. Anything outside that range gives a `ValueError` result.

## Argument validation (all tools)
- `args` must be a JSON object; `None` is treated as `{}`. Unknown argument names are rejected, and so are missing required arguments.
- `str` parameters accept only strings. `float` parameters accept JSON numbers (int or float) but not booleans, and must be finite.
- `int` parameters accept integers and integral floats (e.g. `10.0`). Non-integral floats and booleans are rejected.
- Numeric strings such as `"1779120000.0"` or `"13:00"` are never converted to numbers: they are type errors. This is what makes the reference t08/t20/t22 traces behave as their final answers describe.
- For parameters whose default is `NOT_GIVEN`, both `null` and the literal string `"NOT_GIVEN"` mean "not given". The exception is `latitude`/`longitude` in `modify_reminder`, where `null` means "clear the location".
- Errors are returned as `"<Kind>: message"` (TypeError, ValueError, NoDataError, DuplicateError, PermissionError) with `ok=false` and `result=null`.
- Unknown tools return the exact message format from `trace_format_example.json`.
- `result` is always JSON-normalised. `args` echoes the call's arguments.

## Tools
- `add_reminder`:
  - Content must be non-blank.
  - Latitude and longitude must be given together, within ±90 and ±180.
  - Past times are allowed.
  - Sets `creation_timestamp` to now.
  - Returns a new id: a deterministic UUID derived from SHA-256 of (task id, counter), checked against existing ids so it never collides.
- `modify_reminder`:
  - At least one of content, time, latitude or longitude must be given, otherwise `ValueError`.
  - Fields that aren't given keep their values.
  - After the update, latitude and longitude must both be set or both be null.
  - `creation_timestamp` is set to now ("updated automatically").
  - Returns the `reminder_id`.
  - `NoDataError` if the id is not found; `DuplicateError` if more than one row has that id.
- `search_reminder`:
  - At least one criterion is required (`ValueError` otherwise), and all given criteria must match.
  - Id, latitude and longitude match exactly. Timestamp bounds are inclusive.
  - Results are full rows (all six columns). They are sorted by match score (when content is given), then by reminder time ascending; no matches gives an empty list.
- Fuzzy content matching:
  - Text is lower-cased, possessive "'s" is dropped, and punctuation is stripped.
  - Search stop-words are removed and light plural stemming is applied.
  - A reminder matches if any of these holds:
    - the query appears as a whole phrase in the content;
    - at least half of the query's meaningful words match a content word (equal, a prefix of at least 4 letters, or a similarity ratio of 0.85 or more for words of 5+ letters);
    - the whole-string similarity is 0.8 or more.
- `remove_reminder` deletes every row with that id and returns the id. `NoDataError` if the id is not found.
- `get_current_timestamp` returns the fixed now as a float.
- `timestamp_to_datetime_info` converts to Los Angeles local time and rounds fractional seconds down. It returns exactly year, month, day, hour, minute, second and isoweekday (1–7).
- `datetime_info_to_timestamp` reads the fields as Los Angeles local time. An invalid calendar date or time, or a year outside 1..9999, gives `ValueError`. Returns a float.
- `shift_timestamp` applies weeks and days on the local calendar (same wall-clock time across DST changes) and hours, minutes and seconds as absolute seconds.
- `get_current_location` returns `{latitude, longitude}` from `SETTING[0]`. It gives `PermissionError` if `location_service` is false, and `NoDataError` if there is no setting or no coordinates.

## Grading: general
- Every expectation is computed from `pre`: the clock (same rule as the env), the reminders, and the device location. Nothing is tied to fixed ids, so drifted pre-states are graded consistently.
- Only reminder rows are compared. They are compared by (content, reminder_timestamp, latitude, longitude). `creation_timestamp` and ids are ignored, so deleting and re-adding a reminder counts the same as editing it.
- Action tasks:
  - `post` must equal `pre` with exactly the expected removals, edits and additions.
  - Every other reminder must be identical: content exactly equal, time within 1 ms, coordinates within 1e-9.
  - No extra reminders may exist.
- Requested times must be right to the minute (within ±59 s). Requested locations must be within 6e-4° per axis, which allows rounding to 3 decimals.
- New reminders must have no location unless the user asked for one.
- When an edit keeps the content, the content must be identical up to case and punctuation; extra words are allowed. Any field the user didn't ask to change must stay unchanged.
- The final answer is not graded for add, edit or remove tasks: `null` or any text is fine, and only the outcome counts.
- Answer tasks (t17–t21) and no-op tasks (t22–t23) require the reminders to be unchanged.
- A missing or empty answer fails the answer tasks. Answers are cut to 20,000 characters before analysis to bound runtime.
- How a reminder counts as "mentioned" in an answer:
  - its whole content appears; or
  - one of its unique, distinctive words appears. Generic verbs, time words and stop-words are excluded, and common words such as "book", "game" or "dry" don't count alone; or
  - two of its key words appear, at least one of them unique.
- Mentions of other reminders are allowed in sentences or lines that contain a negating or contrasting cue (not, no, n't, but, however, instead, except, unrelated, …).
- Clock times in answers are recognised as h:mm, h am/pm, "h in the morning/evening", noon or midnight. "h:mm" without am/pm counts as both am and pm.
- `verify` never raises. Malformed inputs or an unknown task id give FAIL.

## Grading: per task
- **t01:** "5/27 at 10am" means May 27 10:00 local this year (next year if already past). Content must contain "passport" and "renew…".
- **t02:** "Tomorrow 5PM" means local date + 1 at 17:00. Content must contain "chocolate" and "milk".
- **t03:** "Tuesday at 7 in the morning" means the next Tuesday 07:00 after now (May 19). If the next one is today, next week's is also accepted. Content must contain "recycl…".
- **t04:** "In two hours" means now + 7200 s. Content must contain "laundry" and "dry…".
- **t05:** "Tomorrow evening" means any time from 17:00 to 21:00 inclusive on local date + 1. Content must name grandma (grandma/grandmother/granny/nana/gran) and a calling verb (call/phone/ring/dial/facetime/video).
- **t06:**
  - Expected: one new reminder today at 18:00 (tomorrow if 18:00 has passed), at the device location from `pre` SETTING, with content containing "bike/bicycle" and "lock".
  - If location services are off, the task can't be done; PASS only if nothing changed.
- **t07:** One new reminder next Sunday at 12:00, with the coordinates of the pre-state reminder whose content contains "bathing". Content must contain "return" and "swim…" or "bathing suit".
- **t08:** Exactly two new reminders next Tuesday: one at 09:00 containing "water" and "bill", one at 13:00 containing "plumber". A single combined reminder fails.
- **t09:** "Upcoming reminder" means the reminder with the earliest time strictly after now (ties: any one). It must move to tomorrow 17:00 with the same content and location.
- **t10:** "This Saturday" means the first Saturday on or after today. The "mom" reminder on that date moves one calendar day later at the same wall-clock time. The other "Call mom" must be untouched.
- **t11:** Snooze means the reminder's own time + 30 minutes, not now + 30. Content and location stay the same.
- **t12:**
  - The "dentist" reminder's content must mention "crown" and "dentist/dental". Its time and location stay the same.
  - It must no longer mention "reschedul…" or "cleaning", unless the content is phrased as a negation ("not" or "instead").
- **t13:**
  - The dry-cleaning reminder's location becomes the device location; its content and time stay the same.
  - If location services are off, PASS only if nothing changed.
- **t14:** Remove exactly the upcoming reminder (defined as in t09).
- **t15:** Remove exactly the reminder whose content contains "warrior".
- **t16:** "Already gone off" means `reminder_timestamp <= now`. Remove exactly all of them and nothing else.
- **t17:**
  - The answer must mention the upcoming reminder.
  - No other reminder may be mentioned before it (unless in a negating sentence).
  - If the answer states clock times, one of them must be its correct local time (10:30).
- **t18:**
  - "Created yesterday" means `creation_timestamp` in the previous local day [00:00, 24:00).
  - The answer must mention all such reminders and no others, except in negating sentences.
  - If there are none, the answer must say so.
- **t19:**
  - "Due yesterday" means `reminder_timestamp` in the previous local day.
  - The same mention rule as t18 applies.
  - If there is exactly one such reminder and the answer states clock times, one of them must be its local time.
- **t20:**
  - The answer must state the dentist reminder's local time (9 AM / 9:00 / 09:00 / "9 in the morning").
  - It must also state its date: "May 18", "18 May", "5/18", "2026-05-18", or the weekday name (accepted when the date is within the next 6 days), or "tomorrow"/"today" when that applies.
- **t21:**
  - The expected count is the number of reminders whose content contains "ticket" (3).
  - The claimed count is taken from the first of these that matches, after removing list markers, times and dates: a number tied to "ticket(s)"; a number followed by "reminders/items/…"; "total/count/is/are N"; otherwise the first number. It must equal the expected count.
- **t22:**
  - "This weekend" means the Saturday–Sunday containing today, or else the next one.
  - If a "plant" reminder exists in that range (it does), PASS requires no change plus at least one successful `search_reminder` in the trace, as evidence the agent checked.
  - Otherwise one new "water…plant" reminder on Sunday at 10:00 is required.
- **t23:**
  - If any reminder mentions "cat(s)", all of them must be removed.
  - Otherwise (the shipped case) PASS requires no change plus at least one successful `search_reminder` in the trace.

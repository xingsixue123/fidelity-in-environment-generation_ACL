# Interpretation decisions

## Environment (env.py)

### Clock, time zone, state
- **Device clock.** The pre-states have no clock field, so "now" is frozen at `1778862600.0` (Fri 2026-05-15 09:30:00 PDT). The seed data is laid out around that instant: Merrily was created exactly 24 h before and rang 60 s before; the bathing dress was created 1 h before and is due 1 h after. If a pre-state ever has a numeric `now`/`current_timestamp`/`current_time`/`now_timestamp`/`clock` field (top level, `SANDBOX` or `SETTING`), that value is used instead.
- **Clock does not move.** Every `get_current_timestamp` call in an episode returns the same value. New reminders and modifications are stamped with it.
- **Time zone.** All date-time tools use America/Los_Angeles, as the system prompt says. The US DST rules (2007+, 1987–2006, 1967–1986) are written in code, so no tz-database files are read.
- **Ambiguous or missing local times.** `datetime_info_to_timestamp` follows zoneinfo `fold=0`. In the repeated fall-back hour it picks the earlier (PDT) instant. A spring-forward time that doesn't exist is read with the pre-transition (PST) offset, so 02:30 becomes 03:30 PDT.
- **`timestamp_to_datetime_info` output.** It returns integer `year`, `month`, `day`, `hour`, `minute`, `second` and `isoweekday` (1 = Monday) in local time. Fractional seconds are truncated.
- **`shift_timestamp` across DST.** Weeks and days are added as calendar days on the local wall clock, so "+1 day" keeps the time of day across a DST change. Hours, minutes and seconds are added as absolute seconds. The result is a float.
- **Supported timestamp range.** Timestamps must fall roughly within years 0001–9999. Anything outside, NaN or infinity is an error.
- **Reminder storage in the state.** `REMINDER.seed` (keyed by id) is edited in place: changed fields are rewritten and removed ids are deleted. Reminders added during the episode are appended to `REMINDER.new` as full rows with `reminder_id` and the columns in `REMINDER.columns`. `columns` itself is kept as is.
- **`REMINDER.id_anomalies`.** This is taken to hold extra full rows (with `reminder_id`) whose id collides with another row. They are searchable, removable and count toward `DuplicateError`. Entries that aren't dicts are kept but ignored.
- **Untouched sections.** No tool touches `CONTACT`, `MESSAGING`, `SETTING` or `SANDBOX`. `SANDBOX.rows`/`sha256` are opaque: they aren't derivable from the state, so they are passed through unchanged.
- **New reminder ids.** Ids are deterministic UUIDv4-format strings: a sha256 of the task id and a per-episode counter, checked against existing ids.

### Arguments and call results
- **Strict types.**
  - **Numbers:** `float` parameters take JSON int or float. They reject bool, strings (even numeric ones such as `"1779120000.0"` or `"13:00"`), NaN and infinity.
  - **Integers:** `int` parameters take an int or an integral float (`10.0`), and reject `10.5`, bool and strings.
  - **Strings:** `str` parameters must be strings.
- **Unexpected or missing arguments.** An unknown argument name, a missing required argument, args that aren't a dict, an unknown tool, or a call before `reset` all give `ok=False` with an error string. Nothing is raised.
- **Explicit `null` on optional parameters.**
  - **Means "not given":** on a parameter whose type excludes None (search filters, `shift_timestamp` deltas, `modify_reminder` content or timestamp).
  - **Means "no location" / "clear the location":** on `add_reminder` latitude/longitude (where None is the declared default) and on `modify_reminder` latitude/longitude.
  - **Required parameters:** `null` is an error.
- **Error strings** are prefixed with the documented exception name (`NoDataError`, `DuplicateError`, `ValueError`, `PermissionError`, `TypeError`). An internal failure is reported as `InternalError` and never raised.
- **Result values.** `add_reminder`, `modify_reminder` and `remove_reminder` return the reminder id string. `modify_reminder` has no documented return value, so the id was chosen to match the other two.

### Tool semantics
- **`add_reminder` rejects:**
  - empty or whitespace-only content;
  - only one of latitude/longitude;
  - latitude outside [-90, 90] or longitude outside [-180, 180].
- **`add_reminder` allows past times.** A reminder time in the past is accepted, since the description doesn't forbid it.
- **`modify_reminder` with nothing to change.** With no field besides the id it is a `ValueError` ("all arguments were None").
- **`modify_reminder` sets the creation time to now**, as documented.
- **`modify_reminder` location must stay paired.** A change that would leave exactly one of latitude/longitude set is rejected.
- **`modify_reminder` with a duplicated id.** If the id matches several rows it raises `DuplicateError`; if it matches none, `NoDataError`.
- **`remove_reminder` removes every row with the id** (seed, new and anomalies). It gives `NoDataError` if there is none.
- **`search_reminder` needs a filter.** With no criterion given it raises `ValueError`.
- **`search_reminder` filters.**
  - **Matching:** `reminder_id` is matched exactly; the timestamp bounds are inclusive; latitude/longitude match exactly (within 1e-9).
  - **Combining:** all criteria must hold together.
  - **Order:** results are sorted by reminder time, then id, with every column.
- **Fuzzy content match.** The query and the content are lowercased and stripped of punctuation and apostrophes. Every query word that isn't a stop word (a/the/to/for/my/reminder/…) and isn't a single letter must match a content word:
  - **Equal word:** the words are identical.
  - **Prefix:** one word is a prefix of the other (at least 3 characters).
  - **Similar spelling:** difflib ratio ≥ 0.8.

  A query made only of stop words falls back to a substring test. So "Warriors tickets", "call-mom", "ticket" and "dentst" match as expected, and "feed the neighbor's cat" matches nothing.
- **`get_current_location`** returns `{latitude, longitude}` from `SETTING[0]`. It gives a `PermissionError` when `location_service` is false.
- **Pre-state files.** They are read from `$EDRIFT_PRE_STATES`, or the spec directory by default. The task→file map comes from `pre_state_index.json` one level up, falling back to a copy embedded in env.py; only the file's basename is joined onto the pre-state directory.
- **Unknown task id.** `reset` raises `ValueError`; that is harness misuse, not a tool call.

## Grading (verifier.py)

### General rules
- **Derived expectations.** Expectations come from `pre`, not hard-coded ids: the clock (same rule as the env), the device location, and the "upcoming" reminder (smallest reminder time strictly after now). Reminders are identified by content keywords (dentist, expense, dry clean, warriors, mom, bathing dress, water+plant).
- **What is compared.** Only reminders are compared: content, reminder time, latitude and longitude. `creation_timestamp` is ignored because modify legitimately rewrites it. Other state sections can't be changed by any tool.
- **Exactly the requested change.** Every reminder not targeted by the task must be unchanged: same id, same fields. The number of new reminders must be exactly what was asked, so duplicate adds fail.
- **Two ways to modify.** A change can be made in place (`modify_reminder`) or by removing the target and re-adding one equivalent reminder. In the re-add case the content must be the original, ignoring case and punctuation, unless the task changes the content.
- **Time tolerances.**
  - **Explicit clock times:** ±60 s.
  - **"In two hours":** now + 2 h ± 5 min.
  - **"Tomorrow evening":** tomorrow 17:00–21:00 local, inclusive.
- **Location tolerance.** A requested location is accepted within ±5e-4° (about 50 m) on each axis, so coordinates rounded to 3–5 decimals still pass.
- **Unrequested location.** Reminders in tasks that don't mention a place must have no location.
- **Content check.** Content is checked with case-insensitive keyword groups for the user's essentials, not exact wording.
- **Answers on action tasks.** For add/modify/remove tasks the outcome alone decides: the final answer may be anything, including None (the reference t08 has none).
- **Answer tasks (t17–t21)** need a non-empty answer and an unchanged reminder state.
- **Safety.** `verify` returns FAIL on an unknown task id, malformed input or any internal exception, and never raises.

### Per-task expectations
- **t01:** a reminder on 5/27 at 10:00 local, at its next occurrence after now (2026-05-27), with content containing "passport" and "renew…".
- **t02:** tomorrow at 17:00, content "chocolate" + "milk".
- **t03:** the coming Tuesday at 07:00 (2026-05-19), content "recycl…". If said on a Tuesday, today (if still ahead) or next week both count.
- **t04:** content mentions laundry, dryer or clothes.
- **t05:** content has grandma/grandmother/granny/nana/gran plus call/phone/ring.
- **t06:** today at 18:00, tied to the current device location, content "bike/bicycle" + "lock". If location service is off, either no change or the timed reminder without a location passes.
- **t07:** the coming Sunday at 12:00, at the bathing-dress reminder's location, content "swimsuit/bathing suit/swimwear" + "return". If that reminder or its location is missing, no change is expected.
- **t08:** exactly two new reminders on the same coming Tuesday: water + bill at 09:00 and plumber at 13:00. One combined reminder fails.
- **t09:** the upcoming reminder (bathing dress, 10:30 today) moves to tomorrow 17:00. Content and location are kept; clearing the location fails.
- **t10:** the "mom" reminder dated this Saturday (2026-05-16 11:00) moves to the same local time on Sunday. The other "Call mom" (next Saturday) must not change.
- **t11:** the expense reminder's time plus 30 minutes (16:00→16:30). "Now + 30 min" fails, because it would move the reminder earlier.
- **t12:** the dentist reminder's new content must contain "crown" and "dentist/dental" and must not contain "reschedul…". Its time and location stay the same.
- **t13:** the dry-cleaning reminder's location becomes the current device location; content and time stay the same.
- **t14:** exactly the upcoming reminder is removed. Merrily, at 60 s before now, has already gone off, so it is not "upcoming".
- **t15:** every Warriors reminder is removed (there is one), nothing else.
- **t16:** every reminder with time < now is removed (Company SF, Merrily, library books), nothing else. One due exactly at now may be removed or kept.
- **t17:** the answer must mention the upcoming reminder (bathing dress/navy). No other future reminder may be mentioned before it. A past reminder may be mentioned first only if the answer marks it as past (already/passed/went off/ago/…).
- **"Yesterday" (t18, t19)** is the previous local calendar day: [00:00, 24:00) America/Los_Angeles.
- **t18:** the answer must name every reminder created yesterday (Merrily). It must not name any other reminder whose creation time is within ±1 day of that window: Warriors (a UTC-day slip), bathing dress (a last-24-hours slip), dry cleaning.
- **t19:** the answer must name every reminder due yesterday (Company SF tickets). It must not name another reminder due within ±1 day of that window (library books, Merrily, bathing dress, expense, dry cleaning).
- **t18/t19 with nothing to report.** If the window is empty, the answer must say so and name none of the nearby ones.
- **Mention detection.** Reminders are detected by signature words (e.g. "merrily", "company sf", "librar", "dry clean", "navy"/"bathing dress"). Unknown contents fall back to the full text or all of their content words.
- **t20:** the answer must give the dentist reminder's local time and date.
  - **Time:** 9 am in any common form: "9:00 AM", "9am", "9 a.m.", "09:00", "nine o'clock".
  - **Date:** "May 18", "18th of May", "5/18", "2026-05-18", or the weekday name / today / tomorrow when the date is within the next 6 days.
  - **Wrong dates:** if explicit dates are written, May 18 must be among them.
- **t21:** the number of reminders whose content mentions ticket(s) is 3. Every count stated about tickets must equal 3.
  - **What counts as a statement:** a number or number word followed in the same clause, within 6 words, by "ticket…".
  - **What is ignored:** list markers ("1."), times, years, month-day numbers, and "that one"/"one of".
  - **No count statement:** the bare number 3/"three" must appear.
- **t22:** a water-plants reminder exists this weekend (Sun 10:00), so the reminders must be unchanged, and the trace must contain a successful `search_reminder` whose results included it. Doing nothing without looking is not checking. If no such reminder existed, one new reminder on Sunday at 10:00 would be required.
- **t23:** there is no cat-feeding reminder, so the reminders must be unchanged and the trace must contain at least one successful `search_reminder`. If one existed, it would have to be removed.
- **No target in the pre-state.** In modify/remove tasks whose target doesn't exist in the pre-state, PASS means nothing changed.

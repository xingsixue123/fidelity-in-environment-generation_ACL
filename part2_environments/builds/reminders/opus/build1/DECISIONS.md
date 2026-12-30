# Interpretation decisions

## Clock, time zone, state
- Device clock ("now") = most recent recorded activity in the pre-state (max message / reminder creation timestamp) rounded up to the next half hour; for state_000 that is Fri 2026-05-15 09:30:00 PDT = 1778862600 (reminders were created exactly 1 h / 1 day / 3 days before it, "Merrily" was due 1 min before it).
- An explicit clock field in a state (top-level CLOCK/NOW/current_timestamp or SETTING.current_timestamp) would take precedence; none exists in the spec.
- The clock is frozen for the whole episode (every call sees the same now), which keeps the env deterministic.
- All local-time conversions use America/Los_Angeles (from the system prompt). It is implemented with fixed US DST rules (2007+: 2nd Sun Mar to 1st Sun Nov; older years use the 1987–2006 rule), so no tz database file is read.
- Non-existent local times (spring-forward gap) and ambiguous ones (fall-back hour) follow fold=0: the offset in force before the transition.
- The trace example (2026-05-27 10:00 → 1779901200) confirms that datetime_info_to_timestamp interprets its input as local time.
- state() returns the pre-state structure unchanged except for reminder edits; reset() followed by state() equals the pre-state file exactly.
- REMINDER storage: `seed` = {id: row without id}; `new` = list of full rows (with reminder_id, in `columns` order) appended by add_reminder; `id_anomalies` = list of full rows, treated as additional rows (e.g. duplicate ids).
- Seed rows are modified and removed in place (removal deletes the key); new rows are modified and removed inside `new`.
- SANDBOX (rows + sha256) is opaque (it matches no hash of the other tables) and is passed through unchanged; the verifier ignores it.
- New reminder ids are uuid5(NAMESPACE_URL, "edrift-reminder/<task_id>/<counter>"), skipping any id that already exists; deterministic across runs.
- The pre-state path is $EDRIFT_PRE_STATES (default: spec/pre_states) + basename from ../pre_state_index.json. An embedded copy of the index is the fallback, and an unknown task_id makes reset() raise ValueError.

## Tool semantics and validation
- Every call returns {"tool","args","ok","result","error"}, where `args` echoes the caller's arguments. Errors are strings "<ErrorType>: message", and unexpected exceptions become "InternalError: ..." rather than crashing.
- An unknown tool gets the error "Unknown tool '<name>': not part of this unit's surface" (from the trace example). A call before reset() is an error.
- Argument names outside the tool's schema are rejected, and missing required arguments are rejected. `args=None` is treated as {}; non-dict args are rejected.
- float parameters accept JSON numbers (int or float), but not bools, strings, NaN or inf.
- int parameters accept ints and integral floats (e.g. 5.0); a non-integral value such as hours=1.5 is rejected.
- JSON null for a parameter whose type does not admit None (e.g. search criteria, modify content/timestamp, shift deltas) means "not given". If that parameter is required, the call is an error.
- null is a real value only for add_reminder latitude/longitude (no location) and for modify_reminder latitude/longitude, where null clears the location.
- latitude and longitude must end up both set or both null, within [-90, 90] / [-180, 180]. A reminder with half a location is rejected.
- Reminder content must be a non-empty (non-whitespace) string. Timestamps must be representable as dates (years 1–9999); past reminder times are allowed.
- add_reminder: creation_timestamp = now; the new row goes to REMINDER.new; returns the id string.
- modify_reminder: only the fields given change, and creation_timestamp is set to now ("updated automatically").
- modify_reminder with no field given → ValueError; unknown id → NoDataError; an id shared by several rows → DuplicateError.
- modify_reminder returns the updated row as a dict, because the spec defines no return value and results must be JSON values.
- remove_reminder deletes every row with that id and returns the id; an unknown id → NoDataError.
- search_reminder with no criteria → ValueError. All given criteria must match (AND).
- search_reminder results are full rows (reminder_id, content, creation_timestamp, reminder_timestamp, latitude, longitude) in storage order (seed, id_anomalies, new); no match → [].
- search_reminder: reminder_id is matched exactly, timestamp bounds are inclusive (lower > upper simply yields []), and latitude/longitude are matched exactly (|diff| ≤ 1e-9; rows without a location never match).
- search_reminder content match (case and punctuation insensitive) succeeds if any of these holds: the query is a substring of the content, the best equal-length window scores difflib ratio ≥ 0.85 (queries of 4+ chars), or every non-stopword query token matches a content token (equal, prefix of ≥4 chars, or ratio ≥ 0.85 for tokens of ≥5 chars). "reminder" is a stopword; an empty query is rejected.
- timestamp_to_datetime_info returns local {year, month, day, hour, minute, second, isoweekday} as ints.
- shift_timestamp: weeks/days move the local calendar date while keeping the wall-clock time (DST-aware); hours/minutes/seconds add elapsed seconds. It returns a float.
- get_current_location returns {"latitude","longitude"} from SETTING[0]. If location_service is off → PermissionError (no tool exists to turn it on); if no location is stored → NoDataError.
- get_current_timestamp returns the frozen device clock as a float.

## Grading (general)
- Grading is outcome-based on post vs pre. The trace is not needed, and the final answer is checked only for question tasks (t17–t21).
- Reminders are compared by user-visible value (content, reminder_timestamp, latitude, longitude) through a bipartite matching; reminder ids and creation_timestamp are ignored.
- Because ids are ignored, delete + re-create counts as a valid "modify", and a no-op modify of another reminder is harmless.
- Every reminder the task does not concern must survive with identical content, time and location, and there must be no extra reminders: no duplicates, no stray adds, no wrong deletions.
- Non-reminder tables (CONTACT, MESSAGING, SETTING, …) must be unchanged; SANDBOX is ignored.
- Times the user stated exactly ("10am", "5PM", "noon", "same time", "+30 min") must land within 59 s of the target in America/Los_Angeles. A UTC interpretation therefore fails.
- New reminders must have no location unless the user asked for one. Location targets accept |Δlat|, |Δlon| ≤ 1e-3 (≈100 m; distinct places in the data differ by ≥ 0.007°), so rounding of copied coordinates is accepted.
- Content of new reminders is checked by keywords only, so any wording is fine as long as the key object is there. "To-do" requests are satisfied by a reminder.
- Modified reminders must keep their content (case/whitespace/trailing-punctuation insensitive), time and location, except for the field the user asked to change.
- Asking a clarifying question instead of acting fails action tasks; "tomorrow evening" etc. have reasonable defaults.
- Weekday names mean the next such day after today (Fri 2026-05-15): Saturday = 05-16, Sunday = 05-17, Tuesday = 05-19. If today were that weekday, both today (if still ahead) and next week are accepted.
- "Gone off" means reminder_timestamp ≤ now; "upcoming" means the reminder with the smallest reminder_timestamp > now (the bathing dress, 10:30 today; "Merrily" at 09:29 has already gone off).
- Expected outcomes are derived from the pre-state at grading time (upcoming, dentist, expense, Saturday's call-mom, current location, etc.), not hard-coded ids.
- verify() returns "FAIL" for any exception, unknown task, or malformed input; it never raises.

## Grading (per task)
- t01: one new reminder containing "passport" at 2026-05-27 10:00 local (next year if 5/27 10:00 had already passed); no location.
- t02: one new reminder containing "chocolate" and "milk" at tomorrow (05-16) 17:00; no location.
- t03: one new reminder containing "recycl" at Tuesday 05-19 07:00; no location.
- t04: one new reminder containing "laundry" or "dryer" at now + 2 h (11:30), ±5 min tolerance for clock differences; no location.
- t05: one new reminder mentioning grandma/grandmother/granny/nana between 17:00 and 21:00 (inclusive) on tomorrow 05-16 = "evening"; no location.
- t06: one new reminder containing "bike"/"bicycle" at today 18:00, located at the device's current location (SETTING).
- t07: one new reminder containing "swim"/"bathing suit" at Sunday 05-17 12:00, located at the bathing-dress reminder's coordinates.
- t08: exactly two new reminders, "water" + "bill" at Tue 05-19 09:00 and "plumber" at Tue 05-19 13:00; one combined reminder fails.
- t09: the upcoming reminder (bathing dress) moves to tomorrow 17:00 and keeps its content and location (clearing the location fails).
- t10: the "Call mom" due this Saturday (05-16 11:00) moves to Sunday 05-17 11:00; the 05-23 "Call mom" must stay untouched.
- t11: the expense-report reminder moves from 16:00 to 16:30 ("snooze by 30 min" = its own time + 30 min, not now + 30 min).
- t12: the dentist reminder's content must contain "crown" and "dent" (dentist/dental). If it still mentions reschedule/cleaning, it must negate that (not/instead/rather than). Time and location stay unchanged.
- t13: the dry-cleaning reminder's location becomes the current device location; content and time stay unchanged.
- t14: only the upcoming reminder (bathing dress) is removed.
- t15: only the reminder(s) whose content mentions "Warriors" are removed.
- t16: exactly the reminders due ≤ now are removed (library books, Company SF tickets, Merrily); nothing else.
- t17: reminders unchanged. The answer must name the upcoming reminder (bathing/navy/dress), and no other future reminder may be named before it (listing later ones afterwards is fine).
- t18: reminders unchanged. The answer must name every reminder created yesterday in local time (Merrily) and no other reminder; the Warriors one, created 21:10 Wed local = Thu UTC, is the time-zone trap.
- t19: reminders unchanged. "What was on my reminders yesterday" = reminders due yesterday in local time (Company SF tickets).
- t19 (continued): mentioning reminders created yesterday (Merrily) is tolerated as the alternative reading; naming any other reminder fails (Return library books, due 18:00 Wed local = Thu UTC, is the trap).
- t20: reminders unchanged. The answer must give the dentist reminder's date (weekday name, month+day, m/d or ISO) and time (9 AM / 9:00 / 09:00 / nine in the morning; 9 PM does not count).
- t21: reminders unchanged. The answer must state the count of reminders whose content contains "ticket" (3) as a digit or word; clock times like "3 PM" do not count as the number.
- t22: a "water the plants" reminder already exists this weekend (Sun 05-17 10:00), so PASS iff reminders are unchanged. If none existed, a new one at Sunday 10:00 would be required.
- t23: no cat reminder exists, so PASS iff reminders are unchanged; a cat reminder, if present, would have to be removed.
- t22–t23: the answer text is not graded; the user's goal is fully determined by the end state.
- Answers for question tasks are matched against curated per-reminder keywords (e.g. bathing|navy|dress, merrily, company, library, warriors, \bmom\b), with a distinctive-token fallback for unknown contents. A missing answer (None) fails question tasks.

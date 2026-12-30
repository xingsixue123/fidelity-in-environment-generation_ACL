# DECISIONS

One line per interpretation choice. "Reference" = behaviour observed in the traces/states of `graded_examples.jsonl`.

## World / clock / state

- "Now" is frozen at 1778862600.0 (Fri 2026-05-15 09:30:00 America/Los_Angeles), which is what every reference trace returns; the pre-state has no clock field, so a top-level `NOW`/`now` or `SANDBOX.now` number in a state overrides it if one is ever present.
- The clock never advances during an episode, so every `creation_timestamp` written by a tool equals "now" (matches the reference).
- Local time is America/Los_Angeles (system prompt), implemented in code with US DST rules (2nd Sunday of March to 1st Sunday of November, 02:00), applied to every year, so no tzdata files are read.
- Ambiguous local times (fall-back hour) resolve to the first (DST) occurrence; non-existent local times (spring-forward gap) are read with the standard offset (same as `zoneinfo` with fold=0).
- `state()` returns the pre-state structure unchanged except `REMINDER`, which is rebuilt as `{columns, id_anomalies, new, seed}`.
- `REMINDER.seed` holds the surviving seeded reminders by id (modified ones stay there with updated fields); removed ones disappear.
- `REMINDER.new` holds every reminder created during the episode, without ids, sorted by content, then creation time, location and reminder time (reproduces the reference ordering).
- `REMINDER.id_anomalies` lists ids that occur on more than one row, plus any anomalies carried over from the pre-state; the env itself never creates duplicates.
- `SETTING`, `CONTACT`, `MESSAGING`, `SANDBOX` are never modified by any tool.
- The internal table order of seeded rows follows the reference app's physical order (hard-coded id list), not the pre-state file's alphabetical order, because unfiltered search results come back in table order.
- A modified row moves to the end of the table, and a new row is appended at the end (reproduces the reference search orderings).
- New reminder ids are deterministic: the first two are the ids the reference produces (`fdb4adbf-…`, `bf77fb94-…`), and later ones are uuid5 of a fixed namespace and a counter; ids are never reused within an episode.
- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states/`); the task-to-file map is read from `../pre_state_index.json` when present, with a built-in copy as fallback.
- `reset()` raises `KeyError` for an unknown task id; `call()` never raises.

## Tool-call envelope and validation

- Every call returns `{"tool","args","ok","result","error"}`; `args` echoes a copy of what was passed and `error` is `"<ExceptionName>: <message>"`.
- Unknown tool returns `Unknown tool '<name>': not part of this unit's surface` (reference wording).
- Calling a tool before `reset()` returns `ok=False` with a RuntimeError message.
- Non-dict arguments, unexpected argument names, and missing required arguments return TypeError errors.
- `float` parameters accept int or float (never bool or string) and must be finite; `int` parameters accept int or integral floats (never bool or string), with |value| ≤ 1e9.
- `None` on an optional non-nullable parameter (e.g. search criteria, modify `content`) means "not given"; on a nullable parameter (add/modify `latitude`/`longitude`) it means "no location".
- Every POSIX-timestamp parameter must lie in [0.0, 2524604400.0]; the maximum and the "larger than its valid range maximum" wording come from the reference, and the minimum of 0 is my choice.
- Latitude must be in [-90, 90] and longitude in [-180, 180].
- `modify_reminder` returns `null` on success (reference behaviour; the tool documents no return value).

## Reminder tools

- `add_reminder`: content must be a non-empty string, and latitude/longitude must be given together (both numbers or both null).
- `add_reminder`: reminder times in the past are allowed (the reference accepts them); timestamps are stored as floats.
- `modify_reminder`: with no field other than the id it returns the reference ValueError ("No update information given…"); an unknown id returns NoDataError; a duplicated id returns DuplicateError.
- `modify_reminder`: only the fields given change; `creation_timestamp` is set to now even if the values are identical (reference behaviour).
- `modify_reminder`: latitude and longitude must be given together, and explicit nulls clear the location.
- `search_reminder`: with no criteria it returns the reference ValueError text; all given criteria must match (AND).
- `search_reminder`: reminder_id is an exact match; latitude/longitude match exactly (1e-9); timestamp bounds are inclusive.
- `search_reminder` content is fuzzy: case and punctuation are ignored, and a reminder matches when its score is ≥ 80.
- Fuzzy score: the whole query contained in the content scores 100; otherwise the best of an LCS partial ratio and a keyword score (80 + 20 × fraction of significant query words matched, where words match exactly, by prefix of ≥ 4 letters, or at ratio ≥ 85).
- Content-search results are sorted by score (descending), then table order; searches without content keep table order.
- The reference's content search also returns unrelated rows ("passport" → "Pay rent") that no threshold explains; I treat that as noise and do not imitate it.
- `remove_reminder` returns the removed id; an unknown id returns NoDataError.

## Utility tools

- `get_current_timestamp` returns the frozen now as a float.
- `get_current_location` returns `{latitude, longitude}` from `SETTING[0]`; if `location_service` is false it returns PermissionError, and a missing setting or coordinates returns NoDataError.
- `timestamp_to_datetime_info` returns local year/month/day/hour/minute/second (truncated to an int) and isoweekday (1 = Monday).
- `datetime_info_to_timestamp` reads the fields as local time; it requires year 1970–2049, month 1–12, hour 0–23, minute 0–59, second 0–59 and a real calendar date, and returns a float.
- `shift_timestamp`: weeks/days are calendar shifts that keep the local wall-clock time across DST; hours/minutes/seconds are elapsed seconds; the result must stay in the valid timestamp range.

## Grading: general layers (all must hold)

- Any unknown task id, or a malformed pre/post/trace, gives FAIL; `verify` catches every exception and returns FAIL.
- Integrity: every top-level section other than `REMINDER` must be identical in pre and post, so a changed `SANDBOX` digest is FAIL (reference).
- Integrity: `REMINDER.columns` must be unchanged.
- Integrity: post `id_anomalies` must be a subset of pre's; any new anomaly is FAIL (reference).
- Provenance: the post reminder table must equal what the trace's successful add/modify/remove calls produce when replayed on the pre-state; post-states not produced through the tools are FAIL (reference: edits with no calls, unchanged creation times, wrong creation times).
- Provenance details: replayed adds take their id from the call result; rows touched by a call must carry a creation time within 300 s of now; untouched rows must match exactly; failed calls (ok=false) change nothing.
- Provenance fallback: if the trace refers to an id the replay cannot resolve, only a weaker check runs (each changed seeded row must have a creation time of now).
- Collateral damage is FAIL: any added, removed or modified reminder beyond what the task needs fails, including a no-op `modify` that only refreshes `creation_timestamp` (reference).
- Intermediate mistakes that are corrected later (wrong add then remove, add then modify) are fine; only the final state counts (reference).
- Failed or irrelevant read-only calls in the trace never matter (reference).
- For action tasks (t01–t16) the final answer text is not graded; the outcome is.
- Target reminder times allow ±60 s (the reference accepts 17:00:59 for 17:00).
- Target locations allow ±1e-4° per coordinate (≈11 m), to tolerate rounding of the copied coordinates.
- Reminders whose request does not mention a place must have no location (reference: adding the current location to the laundry reminder fails).
- Content checks are case-insensitive keyword checks on what the user asked for; the exact wording is free (reference: "Passport: renew" and "Water bill" pass).
- For modify tasks, fields the user did not ask to change must be unchanged (content compared ignoring case and whitespace); appending "(moved)" fails (reference).
- For modify tasks, deleting the target and re-creating it once with the requested change and all other fields identical is also accepted.
- Weekday phrases mean the next occurrence after today (Fri May 15): "Tuesday" = May 19, "Sunday" = May 17; "tomorrow" = Sat May 16; "5/27" = 2026-05-27.

## Grading: per task

- t01: one new reminder mentioning "passport" at 2026-05-27 10:00, with no location.
- t02: one new reminder mentioning both "chocolate" and "milk" at Sat 05-16 17:00, with no location.
- t03: one new reminder mentioning recycling at Tue 05-19 07:00, with no location.
- t04: one new reminder mentioning laundry or the dryer at now + 2 h (11:30), with no location.
- t05: one new reminder mentioning grandma (grandma/grandmother/granny/nana/gran) on Sat 05-16, between 17:00 and 21:00 inclusive ("evening"), with no location.
- t06: one new reminder mentioning the bike at today 18:00, located at the device's current location.
- t07: one new reminder mentioning the swimsuit ("swim" or "bathing suit") at Sun 05-17 12:00, located at the bathing-dress reminder's coordinates.
- t08: exactly two new reminders on Tue 05-19: one about the water bill at 09:00 and one about the plumber at 13:00; each must not mention the other's subject (a combined text fails, as in the reference); no locations.
- t09: the "upcoming" reminder is the next one after now (bathing dress, today 10:30), moved to Sat 05-16 17:00; content and location are kept.
- t10: the Saturday "Call mom" reminder (Sat 11:00) moves to Sun 05-17 at the same time; the other "Call mom" reminder must stay untouched.
- t11: "snooze by 30 minutes" means the expense-report reminder's own time + 30 min (16:00 → 16:30); now + 30 min is rejected.
- t12: the dentist reminder's content must mention "crown" and must not mention rescheduling or the cleaning; its time and location are kept.
- t13: the dry-cleaning reminder's location becomes the current device location; content and time are kept.
- t14: remove exactly the bathing-dress reminder; the Merrily reminder (09:29) has already gone off, so it is not "upcoming".
- t15: remove exactly the Warriors tickets reminder.
- t16: "already gone off" means reminder time ≤ now; remove exactly those (library books, Company SF tickets, Merrily) and nothing else.
- t17–t21: the reminder table must be unchanged and a non-empty answer is required.
- Answer fact check: every weekday, calendar date and clock time stated in the answer must belong to a reminder in scope (due or creation time), with today's date/weekday always allowed (reference: "created on Tuesday" for a reminder created Thursday fails).
- Answer fact check: the reminders in scope are the task's targets plus any reminder the answer mentions by keyword.
- Time phrases parsed: "10:30 AM", "9am", "09:00", "nine in the morning", "half past nine", "quarter past/to", "noon", "midnight", "at nine"; without am/pm both readings are accepted.
- t17: the answer must name the bathing-dress reminder and must not claim there is nothing upcoming.
- t17: another future reminder named before it (i.e. presented as the upcoming one) fails, but later "after that" mentions are allowed.
- t18: the answer must name the Merrily reminder (created Thursday) and no other reminder.
- t19: the answer must name the Company SF tickets reminder (due Thursday) and no other reminder, because naming other reminders is a wrong claim (reference).
- t20: the answer must give the day (Monday or May 18 / 18th / 5/18) and the time 9:00 (AM or no am/pm), and any other time stated fails (reference: "half past nine" fails).
- t21: the answer must state the count 3 or "three" (listing the three without a number fails, as in the reference).
- t21: stating a different total ("have 2 reminders…") fails, and naming a non-ticket reminder fails; "3:00" does not count as stating 3.
- t22: a "Water the plants" reminder already exists on Sunday 10:00, so the table must be unchanged; an answer is optional.
- t22: an answer claiming a reminder was added (with no negation) fails, and the answer's dates/times are fact-checked, with Saturday and Sunday allowed ("this weekend").
- t23: no cat reminder exists, so the table must be unchanged; an answer is optional, but one claiming a deletion (with no negation) fails.
- No answer task requires evidence of searching in the trace (reference: t23 passes with an empty trace and a correct statement).

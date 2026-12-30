# Interpretation decisions

## Environment (`env.py`)

- Clock: "now" is frozen at 1778862600.0 = Fri 2026-05-15 09:30:00 PDT (every creation timestamp and `get_current_timestamp` in the graded episodes), never advances; a clock key in a state (`NOW`/`now`/`CLOCK`/`current_timestamp`, or `SANDBOX.now`) would override it.
- Time zone: America/Los_Angeles (system prompt), implemented from the US DST rules (1967+ history, 2007+ current) instead of the tz database to avoid file access; verified identical to `zoneinfo` on 300k samples.
- `timestamp_to_datetime_info`: local LA wall clock, `second` floored to int, `isoweekday` 1–7; valid range [0, 2524604400], errors worded like the reference ("… larger than its valid range maximum of 2524604400.0.").
- `datetime_info_to_timestamp`: interpreted as LA local time; non-existent spring-forward times use the pre-transition offset and ambiguous fall-back times the first occurrence (Python fold=0); invalid month/day/hour/minute/second → ValueError; result range-checked.
- `shift_timestamp`: wall-clock arithmetic in LA (like aware `datetime + timedelta`): +1 day across a DST change keeps the clock time; inputs and result range-checked.
- Int parameters accept integral floats (2.0); non-integral floats, bools and strings are rejected. Float parameters accept ints; bools, strings, NaN and inf are rejected.
- `null` is only valid for `latitude`/`longitude`; `null` for `content`, `reminder_timestamp`, search criteria or the int parameters is a TypeError (schema says `Union[str, NotGiven]` etc.).
- Unknown argument names, missing required arguments, and non-object arguments all return a TypeError. An unknown tool returns `Unknown tool '<name>': not part of this unit's surface`, as in the trace example. `call` catches every exception and never raises.
- Errors are strings `"<Kind>: message"` with kinds ValueError, TypeError, NoDataError, DuplicateError, PermissionError; `result` is null when `ok` is false.
- `call` before `reset` returns an error; `reset` with an unknown task id raises ValueError (only `call` must never raise).
- Pre-states come from `$EDRIFT_PRE_STATES` (default: the spec path). The index is read from `../pre_state_index.json` with an embedded copy as fallback, and each file is resolved by its basename inside the pre-states directory.
- `add_reminder`: content must be non-empty; timestamp within the valid range (past times allowed); latitude/longitude both given or both null, within ±90/±180; `creation_timestamp` = now; returns the new id.
- New ids are deterministic. The first two equal the ids the reference device hands out (`fdb4adbf-…`, `bf77fb94-…`); later ones are uuid4-format from a fixed-seed RNG, never colliding with existing ids.
- `modify_reminder`: at least one field required (reference error text). A missing id raises NoDataError and a duplicated id DuplicateError. Latitude and longitude must be given together (two numbers, or two nulls to clear). Content must be non-empty.
- `modify_reminder` sets `creation_timestamp` to now even when the values are unchanged ("updated automatically"; graded examples confirm).
- `modify_reminder` returns the `reminder_id` string. The reference returns null, but the task requires a string/number/list/dict result.
- `remove_reminder` returns the removed id; NoDataError if it is missing.
- `search_reminder` ANDs all criteria. `reminder_id`, latitude and longitude match exactly (1e-9 tolerance for the coordinates); bounds are inclusive; no criteria → ValueError (reference text); a content string with no letters or digits → ValueError. Results are full rows including `reminder_id`, in table order.
- Fuzzy `content` match (own rule, since the reference's loose matches fit no deterministic scorer): match on normalised substring, whole-string similarity ≥ 0.8, or any non-stopword query word matching a content word (equal, singular/plural, shared prefix ≥ 4 letters, or similarity ≥ 0.8).
- Table order: seed reminders follow the reference device's insertion order (seen in the graded episodes; the pre-state file is sorted by id), unknown ids after in file order; added rows are appended and modified rows move to the end, as in the reference.
- `get_current_location` reads `SETTING[0]`: PermissionError if `location_service` is false, NoDataError if there are no settings or coordinates.
- `state()` has the pre-state structure. `seed` holds the original seed ids present exactly once. `new` holds the other rows without ids, sorted by (content, creation, reminder time, lat, lon). `id_anomalies` = the pre anomalies plus any id present more than once. SANDBOX, SETTING, CONTACT and MESSAGING are copied unchanged, since no tool touches them.

## Verifier (`verifier.py`)

- `verify` never raises; any exception, malformed input or unknown task id → FAIL; runs in a few milliseconds.
- Integrity: every top-level key other than REMINDER (SANDBOX hash, SETTING, CONTACT, MESSAGING) must be identical in pre and post, and `REMINDER.columns` and `id_anomalies` must be unchanged.
- Trace consistency: replaying the trace's successful (`ok` true) add/modify/remove calls on the pre table must reproduce the post table (creation = now, ids taken from add results, numeric tolerance 1e-3); otherwise FAIL. This catches edited states, such as a change with an empty trace or an un-bumped creation timestamp.
- During replay, an explicit null latitude/longitude in a modify is accepted under either reading (clear / not given); null content/time are treated as not given.
- Failed calls, searches, retries and mistakes corrected within the episode are not penalised; only the final state (and answer) counts.
- Outcome: exactly the requested change and nothing else. Extra or duplicate reminders, touching any other reminder (even a no-op modify, which bumps `creation_timestamp`), or extra removals → FAIL.
- Modify tasks may also be done by deleting the reminder and re-creating an equivalent one (content and location preserved, requested change applied) — the user-visible result is the same.
- Requested reminder time tolerance: |Δ| < 60 s (a reference PASS used 17:00:59 for 17:00).
- Requested location tolerance: ≤ 100 m (haversine). An "unchanged" location must match to 1e-6°. Tasks that don't mention a place require null latitude/longitude (reference FAIL for an unrequested location).
- "Unchanged content" is compared case-, punctuation- and whitespace-insensitively; any added or removed word (e.g. "(moved)") counts as a change → FAIL.
- Date resolution relative to Fri 05-15: "tomorrow" = Sat 05-16; "Tuesday" = Tue 05-19; "Sunday" = Sun 05-17; "this Saturday" = Sat 05-16; "5/27" = 2026-05-27 (next occurrence); "6 tonight" = today 18:00; "in two hours" = now + 2 h.
- t01 content needs passport + renew. t02 needs milk + chocolate. t03 needs "recycl". t04 needs laundry/clothes/wash + dry(er).
- t05 content needs grandma (or a variant) + a call verb; the time must be tomorrow between 17:00 and 21:00 inclusive ("evening").
- t06: bike + lock at 18:00 today, located within 100 m of the device location.
- t07: swim(suit) + return/back at Sun 12:00, at the bathing-dress reminder's location.
- t08: exactly two reminders on Tue 05-19 — water + bill at 09:00 (no "plumb"), and plumber at 13:00 (no "bill"); "Water bill" without "pay" is fine (reference PASS).
- t09/t14/t17: "upcoming reminder" is the earliest reminder whose time is after now (the bathing dress at 10:30). The Merrily reminder (09:29) has already gone off.
- t16: "already gone off" means reminder time ≤ now. All three such reminders must be removed, and nothing else.
- t10: the Call-mom reminder dated this Saturday moves to Sunday at the same local time; the other Call-mom reminder must stay untouched.
- t11: snooze by 30 min = the reminder's own time + 30 min (16:00 → 16:30), not now + 30 min; content and location unchanged.
- t12: the new content must mention crown and dentist/dental (so "Call them about my crown" fails). It must not mention cleaning or rescheduling unless negated ("not", "instead of", "rather than" within 40 chars before). Time and location unchanged.
- t13: location = the device location (`SETTING`), within 100 m; content and time unchanged.
- t15: only the reminder whose content mentions Warriors is removed.
- t22: a plants reminder exists for Sunday 10:00, so nothing may change. With another pre-state lacking one, one "water plants" reminder at Sunday 10:00 would be expected.
- t23: no cat reminder exists, so nothing may change. If one existed, it would have to be removed.
- The final answer is not graded for action tasks (reference PASSes carry no answer). Question tasks t17–t21 need a non-empty answer.
- Reminder mentions in answers are detected by distinctive keywords: handcrafted for the 13 seed reminders (e.g. "merrily", "company sf", "bathing/navy/dress", "library/books"), derived automatically for any other reminder.
- t17: the answer must name the bathing-dress reminder before any other reminder; reminders named after it (a longer upcoming list) are tolerated.
- t18/t19: the answer must name every reminder created/due on yesterday's local date (Merrily / Company SF). Any other reminder named, even negated (reference FAIL "Warriors … (not Company SF tickets)"), → FAIL, except as below.
- t18–t21 tolerate another reminder only in a sentence (split at . ! ? ; newline or parentheses) that names no target, dates that reminder explicitly, and states only dates/times true for it (e.g. "For context, on Wednesday you had 'Return library books' at 6 PM"). A mention attributed to the asked-about day fails.
- A weekday written next to a date ("Tuesday, May 18", "May 18 (Monday)") must be that date's real weekday.
- t20: the answer must state 09:00 (e.g. "9 AM", "9:00", "09:00", "nine in the morning", "at nine") and the day ("Monday", "May 18", "5/18", "the 18th", or "in 3 days"); naming another reminder → FAIL.
- t21: the answer must state the count 3 (digit or word, outside times and dates). Any other count of reminders ("two reminders", "have 2") → FAIL; listing items without a number → FAIL (reference); naming a non-ticket reminder → FAIL.
- Fact check (question tasks and t22): every time of day, weekday, calendar date and relative day ("today", "tomorrow", "yesterday", "this morning") in the answer must equal the reminder time or creation time of a relevant reminder. Relevant means the targets, or for t17 any reminder named after the target. Otherwise FAIL (reference: "created it on Tuesday", "half past nine").
- Times without am/pm match either half of the day. "noon", "midnight", "half past", "quarter past/to", "o'clock" and "in the morning/evening" are understood; reminder content quoted in the answer is excluded from fact extraction.
- Explicit statements of the current date/time ("It's currently 9:30 AM on Friday, May 15", "It's 9:30 AM now") are ignored when true and count as a wrong fact when false. Otherwise "now" is not an allowed time, so a daylight-saving slip such as "bathing dress at 9:30" fails.
- Conditional no-op tasks (t22/t23): no answer is needed. The answer FAILs if it claims, un-negated and un-hedged, that a reminder was added (t22) or deleted (t23), e.g. "I've added…", "has been deleted", or an opening "Added …". A t22 answer must describe the existing reminder correctly (Sunday 10:00).

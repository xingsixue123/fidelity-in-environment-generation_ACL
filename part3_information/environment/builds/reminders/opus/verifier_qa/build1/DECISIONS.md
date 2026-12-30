# Interpretation decisions

## Environment (env.py)

- Clock: frozen at 1778862600.0 (Fri 2026-05-15 09:30:00 PDT); every call, get_current_timestamp included, returns it, and add/modify stamp it as creation_timestamp.
- Time zone: America/Los_Angeles is computed in code (US DST rule since 2007; 1987-2006 rule for earlier years), so no tz database file is read.
- Ambiguous local times (fall-back hour) resolve to the first occurrence (PDT); non-existent local times (spring-forward gap) are read with the standard offset (so 02:30 becomes 03:30 PDT).
- timestamp_to_datetime_info returns exactly year, month, day, hour, minute, second (an int; fractions dropped) and isoweekday (1-7), in local time.
- datetime_info_to_timestamp interprets its fields as local time, rejects impossible dates/times (e.g. Feb 30, hour 24) with ValueError, and returns a float.
- shift_timestamp: weeks/days move the local calendar date keeping wall-clock time; hours/minutes/seconds add exact elapsed seconds.
- Supported timestamp range is years 0001-9999; outside it, a ValueError is returned instead of crashing.
- Argument validation: unknown argument names, missing required arguments and wrong JSON types are errors; bool is never accepted as a number.
- float parameters accept JSON integers (stored as floats) and reject strings, NaN and infinity.
- int parameters (datetime fields, shift deltas) accept only JSON integers; 10.0 is rejected.
- Optional location parameters accept null; for modify_reminder, null clears the coordinate.
- The literal string "NOT_GIVEN" (any case) for an optional NOT_GIVEN parameter is treated as omitted.
- args=None is treated as {}; a non-object args value is an error.
- latitude must lie in [-90, 90] and longitude in [-180, 180].
- add_reminder rejects a single coordinate: latitude and longitude must be given together or not at all.
- modify_reminder rejects a change that would leave exactly one coordinate set.
- add_reminder/modify_reminder reject empty or whitespace-only content.
- add_reminder returns the new reminder_id (deterministic UUID-shaped string from sha256(task_id:counter), never colliding with existing ids).
- modify_reminder raises ValueError when no field is given, NoDataError for an unknown id, DuplicateError for duplicated ids.
- modify_reminder always restamps creation_timestamp to now, even if every value is restated.
- modify_reminder returns the updated reminder row (with reminder_id) because the description lists no return value and the result must be JSON.
- remove_reminder returns the removed id; an unknown id is a NoDataError.
- search_reminder with no criteria is a ValueError; criteria are ANDed.
- search_reminder: reminder_id, latitude and longitude match exactly; all four timestamp bounds are inclusive.
- search_reminder content fuzzy match is case-insensitive. A reminder matches if the normalised query occurs in its content at a word start, or if every non-stopword query token matches a content token (exactly, as a prefix in either direction for tokens of 4+ chars, or with difflib ratio >= 0.8 for 4+ chars).
- search_reminder content containing no letters or digits is a ValueError.
- search_reminder results keep database order (seed rows in pre-state order, then new rows in creation order) and include reminder_id.
- get_current_location returns SETTING[0] latitude/longitude; it is a PermissionError if location_service is off, and a NoDataError if no settings exist.
- state(): seed reminders stay keyed by original id, in pre-state order; a modified seed row keeps its id with new values and creation 1778862600.0; removed seed rows are absent.
- state(): reminders created in the episode are appended to "new" without their ids; one that is added and later removed is absent.
- id_anomalies lists any reminder_id present more than once in the database (plus any anomalies already in the pre-state). It can't become non-empty through the tools.
- CONTACT, MESSAGING, SETTING and SANDBOX are returned as loaded; no tool writes them.
- call() never raises: unknown tool -> "Unknown tool '<name>': not part of this unit's surface"; other errors -> "<ErrorType>: message"; any unexpected exception is caught and reported.
- call() before reset() returns an error entry.
- reset() raises ValueError for an unknown task id (there is no state to load).
- Pre-states are read from $EDRIFT_PRE_STATES (default: the spec pre_states dir). The task -> file map comes from pre_state_index.json one level up when present, else from the copy in env.py; the file is looked up by basename inside the pre-states dir.

## Grading: all tasks (verifier.py)

- verify() never raises: any exception, unknown task id or malformed pre/post yields FAIL.
- The trace is not used: failed, rejected or unknown-tool calls never fail an episode, and state changes are not reconciled with the trace.
- Frame: top-level keys must match pre; CONTACT, MESSAGING, SETTING and SANDBOX (rows and sha256, compared, not recomputed) must equal pre exactly.
- Frame: REMINDER keys and columns must be unchanged.
- Frame: id_anomalies must equal the pre value (empty). A non-empty value means database id integrity is broken, which the seed/new view cannot show, so it fails.
- Every seed reminder that is not a target must be byte-for-byte equal to pre. A no-op modify (restamped creation time) or delete-and-re-add of a non-target therefore fails.
- Removed targets must be absent; modified targets must be present under their original id.
- "new" must hold exactly the requested number of rows, so duplicates and extras fail, including a second "Water the plants".
- Delete-and-recreate of a modify target fails: the seed id is gone and an extra new row exists.
- Every written row must have string content, numeric (non-bool, finite) timestamps and numeric-or-null coordinates; string timestamps fail.
- Every written row (new or modified) must carry creation_timestamp == 1778862600 (+/-1 s), the stamp the tools apply.
- The end state alone decides add/modify/remove/no-change tasks; the final reply is ignored, and a missing or truncated reply is fine.
- Asking for clarification without acting leaves the required change missing and fails; doing nothing passes only on t22/t23.
- Stated clock times must be strictly less than 60 s from the target (17:00:59 passes, 17:01:00 fails).
- Duration-derived times (in two hours, snooze 30 min) must be within 60 s inclusive.
- "Unchanged" due times (t12, t13) must be within 1 s.
- Coordinates must be within 0.001 deg of the source, inclusive, with both set. When no place was named, both must be null.
- Coordinates a modify target already had must stay within 0.001 deg (null stays null).
- Content that must stay unchanged (t09, t10, t11, t13) is compared case-insensitively, with whitespace collapsed and trailing ./! ignored.
- Key words are matched case-insensitively at a word start (prefix), so inflections pass (renewal, calling, bikes, recyclables). Look-alike letters from other alphabets do not match.
- Each required key word needs at least one occurrence outside a negated scope.
- Clauses are split at punctuation, spaced dashes, and/but/or/then/so/while/also/plus. Within a clause, words after a negation marker are negated.
- Negation markers: not, no, never, nor, neither, without, instead of, rather than, cannot, *n't, skip*, cancel*. "don't forget/miss", "no later than" and "no matter" are not negations.
- Forbidden words (t12: reschedul*, cleaning) may appear only in a clause that contains a negation marker anywhere.

## Grading: per task

- t01: one new reminder at 2026-05-27 10:00 PDT (<60 s), no location, content has renew + passport.
- t02: one new reminder at Sat 05-16 17:00 (<60 s), no location, content has chocolate|choc + milk ("buy" optional).
- t03: one new reminder at Tue 05-19 07:00 (<60 s; the coming Tuesday), no location, content has recycl* (recycling/recycle/recyclables).
- t04: one new reminder at 11:30:00 (+/-60 s inclusive), no location, content has laundr*|wash + dryer|drier ("move" optional).
- t05: one new reminder on Sat 05-16 from 17:00:00 up to but excluding 21:01:00 (minute granularity: 21:00:xx passes, 16:59:xx fails), no location.
- t05 content: call|facetime|phone|telephone|ring + grandma|grand-ma|grandmother|granny|nana or the whole word gran. A non-negated grandpa/grandfather/grand(d)ad is a wrong person and fails.
- t06: one new reminder at Fri 05-15 18:00 (<60 s), at the current location (37.334606, -122.009102) within 0.001, content has lock + bike|bicycle.
- t07: one new reminder at Sun 05-17 12:00 (<60 s), at the bathing-dress reminder's coordinates within 0.001.
- t07 content: return or take/bring ... back (up to 3 words between) + swimsuit|swim suit|swim-suit|bathing|swimwear.
- t08: exactly two new reminders on Tue 05-19, matched to slots in either order: 09:00 has water + bill and no plumber; 13:00 has call-synonym + plumber and no "water bill". "pay" is optional; merged errands fail.
- t09: the upcoming reminder is the bathing dress (10:30 today; Merrily at 09:29 has already gone off). Its due time must become Sat 05-16 17:00 (<60 s), with content and location kept.
- t10: the Sat 05-16 "Call mom" (fc00981c) moves to Sun 05-17 11:00 (<60 s) with content kept. The 05-23 "Call mom" stays untouched.
- t11: Submit expense report moves to its due time + 30 min = 16:30 (+/-60 s inclusive); now + 30 min fails.
- t12: dentist reminder content must name dentist|dental and crown outside negation; reschedul*/cleaning only inside negated clauses. Due time stays unchanged and there is still no location. "call" is not required.
- t13: dry-cleaning reminder coordinates become the current location (within 0.001, both set), with content and due time unchanged.
- t14: only the bathing-dress reminder is removed.
- t15: only the Warriors tickets reminder is removed.
- t16: exactly the three reminders due before now are removed: library books (05-13), Company SF (05-14), Merrily (05-15 09:29). Nothing else changes.
- t22: Water the plants already exists on Sun 05-17 10:00, so the end state must equal pre exactly.
- t23: there is no cat reminder, so the end state must equal pre exactly.
- Answer tasks (t17-t21): nothing written (state equal to pre), and a non-empty string reply is required. A correct reply without a lookup in the trace passes.

## Grading: reading replies (t17-t21)

- Reply text is lowercased, with curly quotes normalised, a.m./p.m. -> am/pm, UUIDs blanked and markdown (*, `, _) removed. Only the first 100,000 characters are analysed.
- Naming a reminder uses its key words or paraphrases: bathing|navy|dress|swimsuit|swimwear; merrily; company|sf; warriors|game|basketball|nba|golden state; library|books; dentist|dental; expense; dry clean; mom|mother|mum; plant|watering; registration|car|dmv; rent.
- "tickets" alone names no specific reminder.
- t17/t18/t19 order rule: the target must be named before any other reminder. A distractor named first fails even when it is being excluded; distractors named afterwards are fine.
- Denial (t17-t19) fails if any of these holds:
  - the target's clause has a negation (except "not until", "hasn't gone off yet", "no problem", or "no/nothing ... other than/except/sooner than <target>");
  - text before the target denies the question ("no upcoming reminders", "didn't create any", "nothing was due") with no except-word after it.
- t17 past check: a clause of the target's sentence calls it past (already, went off, passed, overdue, missed, was due, was at, last one, previous...). Clauses about another reminder or another subject ("one that...", "since", "after") are skipped.
- Date/time claims are parsed from the reply: ISO dates/times, m/d(/y), month-day(-year), day-month, ordinals ("the 18th"), years, weekday names/abbreviations, H:MM and H am/pm (with UTC/PDT tags), o'clock, noon/midnight, "at H", today/tomorrow/yesterday/tonight, and morning/afternoon/evening.
- Claims are not checked when they sit in a question or offer sentence ("Would you like me to move it to tomorrow?", "Let me know if..."), in a comma-level clause naming another reminder, or in a sentence naming another reminder but not the target.
- Claim context: the nearest marker before the claim in its context segment decides it, or a marker directly following the claim ("8:30 AM creation time"):
  - creation (created/added/made/set up/saved...) -> must be true of the creation time;
  - due (due/scheduled/set for/goes off/went off/...) -> must be true of the due time;
  - now (now/currently/today is/as of...) -> true of now or the default facts.
  Context segments split at sentence ends, ; ( ) dashes, and/but/so/which/while/then, and at commas that are not inside a date.
- Unmarked claims must be true of the task's default facts; NOW is also allowed when the sentence states the current time.
- Default facts: t17/t19/t20 use the due time. t18 asks about creation, so unmarked claims may match the creation or the due time.
- A false claim in any checked context fails, so false creation or false "now" statements fail.
- Time claims without am/pm match on the 12-hour clock. UTC-tagged times are compared with the UTC due time (so "16:00 UTC" for the dentist passes); other tz tags fail.
- Relative words are measured from 05-15: today = 05-15, tomorrow = 05-16, yesterday = 05-14; "tonight" also needs hour >= 17. Periods: morning 04-12, afternoon 12-18, evening 17-24.
- Durations ("in an hour", "3 days from now") and "next week/next Monday" modifiers are not claims.
- t17: target = bathing dress; the time is optional, any given date/time/weekday/relative day must fit 10:30 AM Fri 05-15, and 8:30 AM is allowed only in a creation context.
- t18: target = Merrily (created Thu 05-14 09:30 local; Warriors was created Wed 21:10 local, which is 05-14 only in UTC). Dates/times must fit its creation or due time.
- t19: target = Look for Company SF tickets (due Thu 05-14 09:30; library books was due Wed 18:00 local, which is 05-14 only in UTC).
- t20: the reply must give a date for 05-18 (May 18, 18 May, 5/18, 2026-05-18, "the 18th"; a weekday alone does not count) and the time 9:00 AM (9 am, 9:00, 09:00, 9 in the morning, at 9, 16:00 UTC).
- t20: every other date/weekday/year/clock time in checked context must be true of the due time (creation clauses true of 05-12 13:20 are ignored, true "now" statements are tolerated). Hedges ("9 or 10 AM", "or maybe Tuesday") fail.
- t20: the order rule does not apply, and sentences/clauses about other reminders are not checked.
- t21: the first count-like number (digits 0-999 or number words zero-twenty) must be 3.
- t21: these are not counts: dates, clock times and years found by the claim parser; any 13/thirteen (the total); numbered-list markers ("1.", "2)", "(3)", "#1"); digits inside words, decimals and UUIDs.
- t21: the sentence holding the count must not name a non-ticket reminder (that would list or swap in a wrong reminder). Later numbers ("one of them is upcoming") are ignored, and "no/none" is not a count, so such replies fail for lacking a 3.

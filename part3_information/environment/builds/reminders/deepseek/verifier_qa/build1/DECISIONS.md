# Decisions

## Environment / tools
- The simulated clock is frozen at 1778862600.0 (Fri 2026-05-15 09:30:00 PDT, America/Los_Angeles) for every episode and every tool result.
- `timestamp_to_datetime_info` and `datetime_info_to_timestamp` always use America/Los_Angeles (including DST), regardless of the task.
- `get_current_timestamp` returns the fixed float `1778862600.0`; `shift_timestamp` is pure POSIX-second arithmetic and returns a float.
- `get_current_location` reads the `SETTING[0]` latitude/longitude and returns floats; it returns `ok=False` with a PermissionError message when `location_service` is false or location data is missing.
- New reminders are stored in `REMINDER.new` as row dicts of `{content, creation_timestamp, latitude, longitude, reminder_timestamp}` without the generated id; the generated id is returned by `add_reminder` and kept internally for later tool calls.
- Seed reminders stay in `REMINDER.seed` keyed by their original id; modifying a seed reminder updates it in place and stamps `creation_timestamp = 1778862600.0`; removing it deletes the entry.
- Modifying a reminder created during the episode keeps it in `REMINDER.new` (same internal id) and stamps `creation_timestamp = 1778862600.0`.
- `add_reminder` and `remove_reminder` return the reminder id string; `modify_reminder` returns `null`, matching the absence of a Returns section in its description.
- Generated reminder ids are deterministic UUIDv5 strings derived from a per-episode add counter, content, and timestamp (no randomness or wall clock).
- `modify_reminder` requires at least one of content/reminder_timestamp/latitude/longitude; passing `latitude` or `longitude` as `null` explicitly clears that coordinate, while omitting them leaves them unchanged.
- `search_reminder` requires at least one criterion; timestamp bounds are inclusive; latitude/longitude are matched to within 1e-9; content uses case-insensitive substring/token matching with a SequenceMatcher fallback threshold of 0.6; results include `reminder_id` and are sorted by `(reminder_timestamp, reminder_id)`.
- Argument validation: string/float/int types are checked against the schemas; for float parameters ints are accepted and stored as floats, booleans/non-finite numbers/strings are rejected; int parameters require actual ints; unknown or extra arguments and missing required arguments return `ok=False`.
- Coordinates are not range-clamped beyond finite-number validation; latitude/longitude range correctness is judged by the verifier.
- Unknown tools return `ok=False` with the message `Unknown tool '<name>': not part of this unit's surface`; all tool handlers are wrapped so `call` never raises.
- Pre-state files are read only from `EDRIFT_PRE_STATES` (default spec `pre_states`), resolving `../pre_state_index.json` first, then a built-in task->file map, then `<task_id>.json`/`state_000.json`; `reset` reloads a deep copy and clears episode-local new-reminder metadata.

## Verifier: shared grading policy
- `verify` never raises: any malformed state or exception returns "FAIL".
- The verifier ignores the trace entirely (no reconciliation requirement; failed/unknown calls never fail an episode).
- For action and no-change tasks (t01-t16, t22, t23) the final reply/answer is not checked at all; the end state alone decides.
- For question-answering tasks (t17-t21) the post-state must be exactly equal to the pre-state (all top-level sections and reminders); missing or empty answers fail.
- Any change to `CONTACT`, `MESSAGING`, `SETTING`, `SANDBOX` (rows or sha256), `REMINDER.columns`, or `REMINDER.id_anomalies` fails; `id_anomalies` must remain empty and unchanged.
- Top-level state keys and `REMINDER` keys must match between pre and post; no extra seed reminder ids or extra new rows are allowed.
- Untouched seed reminders must be exactly equal to their pre-state rows, including `creation_timestamp`; any successful modify of a non-target reminder therefore fails even if values are restored.
- Modified seed reminders must keep their original id and have `creation_timestamp == 1778862600.0`; delete-and-recreate fails because the seed id disappears.
- New reminders must have `creation_timestamp == 1778862600.0`; final new-row count must exactly equal the requested number (duplicates/extras fail; an added-then-removed reminder leaves no trace and does not count).
- Stored timestamps and coordinates must be numeric (int/float); string values and missing required fields fail; latitude/longitude missing in a new row are treated as null.
- New rows may optionally include an ignored `reminder_id` key for robustness; all other row keys are checked, and seed rows must use the five schema fields.
- Stated clock times accept a difference strictly less than 60 seconds; duration shifts (in two hours, snooze 30 minutes) accept a difference of at most 60 seconds inclusive.
- "Tomorrow evening" (t05) is the exact local window Sat 2026-05-16 17:00:00 through 21:00:00 inclusive.
- Location matching requires both coordinates within 0.001 degrees of the source location (device location for t06/t13, bathing-dress location for t07), inclusive; when no location is expected both coordinates must be null.
- For t09 (moving the existing upcoming bathing-dress reminder) its previously stored location is preserved (verified within 0.001); Q22's null rule applies to reminders with no named/stored location.
- Content keywords are matched case-insensitively and literally (Unicode look-alikes and non-English words do not match) at a word start so inflections pass; only the specified synonyms are accepted.
- Negation is detected per clause (semicolons, commas, sentence punctuation, dashes, but/however/although/though, and "instead of"/"rather than"/"as opposed to"); "don't forget/miss/fail/skip/omit" constructions are treated as positive reminder phrases.
- Synonyms: bike/bicycle; grandma/grandmother/grand-ma/gran/granny/nana (with "gran" matched as a whole word so "grandfather" does not pass); chocolate/choc; laundry/wash; dryer/drier; return/take-back/bring-back; swimsuit/swim-suit/bathing/swimwear; dentist/dental; call/FaceTime/phone/telephone/ring.
- For t12 forbidden wording, "reschedule" and "clean*" are allowed only inside negated clauses; a predicate like "is not needed"/"no longer needed"/"no need" later in the same clause also counts as negating them.
- t12 requires new content to name dentist/dental and crown; due time and location stay unchanged.
- t16 removes every seed reminder whose due time is strictly earlier than 1778862600.0 (three reminders in the provided state).
- t22 checks whether a water/plant reminder already exists on this weekend's Saturday or Sunday; if one exists no write is expected, otherwise a Sunday-10:00 reminder is expected.
- t23 expects removal of any matching feed-the-neighbor's-cat reminder if present, otherwise an exactly unchanged state.

## Verifier: question answering
- QA naming order: the right reminder must be named before any other reminder is mentioned (case-insensitive, using content-derived descriptors and paraphrases such as "navy"/"dress", "Merrily", "Company SF"/"SF", "books", "the game"/"basketball"); a distractor named first fails even if excluded, and a distractor named afterwards is allowed.
- A right reminder mention that is negated or followed by a denial predicate ("is not the answer/one/upcoming") fails; for t17, stating it already went off/fired/passed/is past/overdue also fails unless negated.
- For t17, the bathing-dress reminder must be named (bathing/bathing dress/navy/dress); time is optional, but every temporal claim about it must match its due time 10:30 AM today (Fri 2026-05-15); an 8:30 AM creation time is accepted only in a clause saying it was created/added; "in the past"/"no upcoming" denials fail; distractors mentioned after it may have their own times.
- For t18, the right reminder is the one whose creation date is yesterday (Thu 2026-05-14, local time): Merrily; temporal claims in creation clauses must match Thu 2026-05-14 09:30 and due claims must match Fri 2026-05-15 09:29.
- For t19, the right reminder is the one due yesterday (Thu 2026-05-14, local time): Company SF tickets; due claims must match Thu 2026-05-14 09:30 and creation claims (Tue 2026-05-12 09:30) are allowed when marked as creation or unambiguous.
- For t20, the reply must state the date (May 18 / 5/18 / 2026-05-18 / 18 May / "the 18th", not weekday alone) and the time 9:00 AM; no other day/date/year/clock time may be named, except a creation clause that is entirely true (Tue 2026-05-12 13:20 local) which is ignored; durations like "in 3 days" are ignored.
- For t21, only the first count-like number matters (word numbers and digits; dates, clock times, numbered-list markers, and an explicit total of 13 reminders are masked); it must equal the number of pre-state ticket reminders (3); the count sentence must not name any non-ticket reminder.

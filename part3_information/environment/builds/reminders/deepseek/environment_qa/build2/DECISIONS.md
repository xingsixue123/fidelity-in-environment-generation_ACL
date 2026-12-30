# Decisions

## Environment / tools

- Clock is frozen at `1778862600.0` (Fri 2026-05-15 09:30:00 America/Los_Angeles) for every task and every call; it is never stored in `state()`.
- Pre-states are loaded from `EDRIFT_PRE_STATES` (default spec `pre_states/`), resolving the task map from an index one level up/down or from the embedded map; no other files are read.
- `state()` returns the five pre-state tables in the pre-state structure; `REMINDER.seed` stays keyed by original ids in original key order, `REMINDER.new` is listed in table order without generated ids, and fields are stored verbatim.
- `REMINDER.id_anomalies` is recomputed from duplicate internal ids (always `[]` through these tools); the verifier requires it unchanged and fails if non-empty.
- `add_reminder` generates deterministic version-4-shaped UUIDs from a per-reset counter, checked against existing ids, so runs are reproducible and never collide with seed ids.
- Numeric arguments are accepted as floats for float parameters, ints/bools for float parameters (coerced to floats), and ints/bools for int parameters (coerced to ints); floats are rejected for int parameters; strings are never parsed.
- Argument binding rejects unexpected keyword arguments first, then missing required arguments, then type errors in schema order, then range errors; a non-dict `args` or `None` (treated as `{}`) is handled safely.
- Type-error messages format the actual value as `type(value)` (for example `<class 'int'>`) and the expected annotation from `tools.json`.
- Range errors use inclusive bounds and float formatting (`315529200.0`, `2524604400.0`, `-90.0`, `90.0`, `-180.0`, `180.0`); NaN passes range checks, infinities are rejected.
- NaN values are stored as Python `float('nan')` and serialized as JSON `NaN` (Python's default `allow_nan=True`); conversions of NaN fail naturally with `ValueError`.
- `add_reminder`/`modify_reminder` do not reject past timestamps, duplicate values, empty strings, or whitespace-only content.
- `modify_reminder` with no update fields raises `ValueError: No update information given.` before checking existence; `search_reminder` with no criteria raises `ValueError: No search criteria are given.` after type/range checks.
- `modify_reminder` returns `None`; `remove_reminder` returns the removed id; `add_reminder` returns the generated id; unknown tools return the exact unknown-tool error with `result: null`.
- `modify_reminder` deletes and re-appends the row (same id), sets `creation_timestamp` to `1778862600.0`, keeps omitted fields, clears explicit-null coordinates independently, and leaves seed-vs-new grouping unchanged.
- A lone UTF-16 surrogate in `add_reminder` returns a `PanicException` error before writing; in `modify_reminder` it deletes the matching row and then returns the error, leaving the row absent.
- `remove_reminder` physically deletes every matching row and leaves state unchanged on `NoDataError`; its deterministic predicate text omits the unstable memory address.
- `search_reminder` returns all distinct match dicts in table order when no content criterion is given, or in descending WRatio score order (stable ties) when content is given, then ANDs all other criteria.
- Content search uses a pure-stdlib approximation of rapidfuzz WRatio over `\W -> space`, lowercased, stripped text, with threshold `>= 50` and no truncation; its weights are calibrated so the documented checks give 4 results for "water the plants" and 6 for "rent", and include the dentist for "feed the neighbor's cat".
- Search timestamp bounds are inclusive, lowerbound > upperbound yields `[]`, NaN bounds yield `[]`, and latitude/longitude use exact float equality without tolerance; empty/punctuation-only content queries yield `[]`.
- `get_current_timestamp` returns `1778862600.0`; `timestamp_to_datetime_info` returns the seven exact integer keys in local America/Los_Angeles time, truncating sub-second fractions; ints are accepted and bools are range-rejected.
- `datetime_info_to_timestamp` rejects impossible components with Python's datetime `ValueError` messages, performs no range check on the result, and resolves DST with `fold=0` (ambiguous times use the first/PDT occurrence; nonexistent times use the pre-transition offset, e.g. 02:30 becomes 03:30 PDT).
- `shift_timestamp` performs local wall-clock arithmetic with an aware datetime and `fold=0`; results are not range-checked, float deltas are rejected, and any `OverflowError` is reported as `OverflowError: date value out of range`.
- `get_current_location` reads the first `SETTING` row, returns its stored latitude/longitude, and returns the exact `PermissionError` when `location_service` is false; missing setting rows return a `NoDataError`.
- No-argument tools validate the empty schema, so unexpected keyword arguments are rejected despite `get_current_location` having no parameter type checks.

## Verifier / grading

- `verify` catches all exceptions and returns `FAIL`; unknown task ids and malformed states fail; trace contents are never required to reconcile state because post-state and (for questions) answer are decisive.
- `CONTACT`, `MESSAGING`, and `SETTING` are compared as multisets; `SANDBOX` is compared pre-vs-post (rows and sha256, not recomputed); any other table change fails.
- Reminder rows must have exactly the five expected fields with numeric timestamps/coordinates (`None` only for missing location); string timestamps/coordinates and new rows carrying a `reminder_id` fail.
- Every added or modified reminder must have `creation_timestamp == 1778862600.0`; every unchanged seed row must retain its exact pre-state values including creation time, so no-op or wrong-target modifies fail.
- Add tasks require exactly one (t01-t07) or two (t08) new reminders, zero new rows for modify/remove tasks, exact unchanged non-target seed rows, and no location unless requested.
- t17-t21 require the full state (including every reminder field and fixed table) to equal pre-state; t22/t23 require full state equality and ignore the reply.
- Stated clock times are checked with strict `abs(delta) < 60` seconds; durations (`t04`, `t11`) use inclusive `abs(delta) <= 60`; t05 uses the inclusive Sat 2026-05-16 17:00:00-21:00:00 window; unchanged times/locations use exact equality.
- t11 snooze requires `pre_due + 1800` within 60 s inclusive; now+30 minutes fails.
- Coordinates for t06 (current location) and t07 (bathing dress location) require both values set and each within `0.001` degrees inclusive of the source; one missing coordinate fails.
- Content matching is ASCII case-insensitive at ASCII word starts; lookalike Unicode letters do not match; only the owner-listed synonyms (plus standard inflections) are accepted, and wrong persons/objects/errands fail.
- t03 requires the literal word-start `recycling` (so "recycle" or "recyclables" without "recycling" fails); t08 requires `water`+`bill` and `call`-synonym+`plumber`; t12 requires `dentist`/`dental` + `crown`.
- t12 allows `reschedule`/`cleaning` only in negated clauses (prefix negation or post-negation such as "not needed"/"unnecessary"/"no longer needed"); due time must stay exactly unchanged, and `call` is not separately required.
- Negation detection uses clause prefixes plus post-negation with positive-idiom exceptions (`don't forget`, `no later than`, `not only`, `without fail`, `no doubt`, `not to mention`) and exclusion cues (`instead of`, `rather than`, `excluding`, `except`, `other than`, `apart from`).
- t17 requires naming the bathing-dress reminder (`bathing`, `navy`, `dress`, or swimsuit synonyms) before any other reminder; naming any other reminder first fails even if excluded; denial or "no upcoming" statements fail.
- t17 validates all date/weekday/time/relative-day claims in sentences attributed to the bathing dress against due 10:30 AM Fri 2026-05-15; a true creation clause for 8:30 AM Fri 2026-05-15 is ignored; 8:30 outside a creation clause fails; later distractor clauses after the correct reminder are ignored.
- t18 requires naming the Merrily reminder (`merrily`, `next week`, show/musical/play/theater) before any other reminder, rejecting negated/denied mentions; `game`/`basketball` counts as the Warriors distractor.
- t19 requires naming the Company SF tickets reminder (`company`, `SF`, `tickets`, or look-for-company phrasing) before any other reminder; bare "tickets" counts for this task only when no competing ticket reminder precedes; `books`/`library` counts as the library-books distractor.
- t20 requires both an explicit date form (month-day, day-month, `M/D`, ISO, or "the Nth") and time 9:00 AM; a weekday alone is insufficient, and any other day/year/clock time fails.
- t20 treats clauses containing `created`/`creation` (or `added`/`entered`/`logged` followed by a date/time or in a passive construction) as creation clauses and ignores them only if every date/weekday/year/time/relative claim matches creation Tue 2026-05-12 13:20; false creation claims fail.
- Temporal parsing supports `a.m.`/`p.m.` with periods, word-number hours, noon/midnight, next/last weekday modifiers, and relative day forms (`today`, `tomorrow`, `yesterday`, `in N days`, `N days from now/later/ago`, weekday morning/afternoon/evening).
- t21 masks dates, clock times, years, ordinal days, numbered-list markers, and total-13 phrasing, then uses only the first remaining count-like number (digits or words); it must equal `3`, so hedged `2 or 3` fails and later numbers are ignored.
- t21 additionally fails if the sentence stating the count (including an attached colon/bulleted list continuation) mentions a known non-ticket reminder or obvious non-ticket errand outside a negated/excluded clause; negated/excluded mentions and separate sentences do not fail.
- Verifier equality treats equal int/float numbers as equal, NaN as equal to NaN, and bools as distinct from numbers; order within `CONTACT`/`MESSAGING`/`SETTING` does not matter while reminder JSON structure does.

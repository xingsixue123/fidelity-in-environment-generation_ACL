# Interpretation decisions

Owner answers are followed as given. Everything below is a choice I made where the spec or the answers left room, plus how I implemented the owner's rules. One line per decision.

## Environment (env.py)

### Clock, time zone, ids, loading
- The clock is frozen at 1778862600.0 (Fri 2026-05-15 09:30:00 PDT) for every call and every episode. It is not part of `state()`.
- Local time uses `zoneinfo` America/Los_Angeles. If the system tz database is missing, a built-in rule-based US-Pacific tz is used instead (same results from 1967 on, checked against zoneinfo).
- Ambiguous or non-existent local times (DST changes) resolve with `fold=0`: an ambiguous time gives the earlier (PDT) instant, and a time in the spring gap uses the pre-transition offset (2026-03-08 02:30 -> 03:30 PDT). No task touches these.
- New reminder ids are deterministic version-4 UUIDs derived from sha256(task_id, counter). They never equal a seed id or an existing id, so episodes replay identically.
- `reset()` reads `pre_state_index.json` one directory above `$EDRIFT_PRE_STATES` (default: the spec's `pre_states`). If the index is missing it falls back to an embedded copy, and it opens the file's basename inside `$EDRIFT_PRE_STATES`.
- `reset()` with an unknown task id raises `KeyError`. It is not a tool call, so the never-crash rule does not apply to it.
- `call()` before any `reset()` returns `ok=False` with a `RuntimeError: environment not reset ...` error.

### Table order and `state()`
- Table order is the seed rows in pre-state JSON order (sorted by id), then rows added or modified, in call order. This order shows only in `search_reminder` results without a content criterion.
- `state()` keys `REMINDER.seed` by id (sorted). `REMINDER.new` lists episode-created rows without their id, in creation order: a modify does not move a row within `new`. The other tables are returned exactly as loaded.
- `REMINDER.id_anomalies` lists, with their `reminder_id`, any extra row whose id repeats an earlier row's id. Through the 9 tools it is always `[]`.
- A stored NaN is kept as a Python float NaN in `state()` and in results (Python `json` writes it as `NaN`). It is not converted to null, so "NaN location" stays distinguishable from "no location".

### Argument handling
- `args=None` is treated as `{}`. Non-dict args give `TypeError: arguments must be a JSON object, ...`. A tool name that is not a string, or not one of the 9, gives the owner's `Unknown tool '<name>': not part of this unit's surface` text.
- The trace entry's `args` is a deep copy of the arguments as passed, not the coerced values.
- Validation order is: missing required argument, then unexpected keyword (the order of `inspect.Signature.bind`), then type checks in declared parameter order, then range checks in declared order. Only after all of these does the tool run.
- Type-error text uses `str(type(value))` for `<type>` and the `type_annotation` string from tools.json for `<annotation>`.
- Range checks run on the raw value before it is converted to float, so a huge int such as `10**400` gives the range ValueError instead of an OverflowError.
- Range-error bounds are printed as floats (`315529200.0`, `-90.0`, `180.0`).
- `get_current_timestamp` and `get_current_location` take no arguments. Passing any gives `TypeError: got an unexpected keyword argument '<name>'`. `get_current_location` has no other checks and reads `SETTING[0]`.

### Error texts the owner left open
- The "no update" error reads `ValueError: No update information given. Please provide at least one of content, reminder_timestamp, latitude or longitude.`
- The "no criteria" error reads `ValueError: No search criteria are given. Please provide at least one search criterion.`
- DuplicateError (unreachable through the tools) reads `DuplicateError: Multiple db entries matching reminder_id='<id>' found (<n> rows)`.
- remove_reminder's NoDataError uses a polars-like `<Expr ...>` repr whose "memory address" is a deterministic counter, so the text varies per call but not per run.
- A lone-surrogate content gives a `PanicException: called `Result::unwrap()` ... surrogates not allowed ...` text, ASCII-escaped. In add_reminder nothing is written. In modify_reminder the row stays deleted, as the owner described.
- In `shift_timestamp`, every OverflowError (from timedelta or datetime) is reported as `OverflowError: date value out of range`. Other Python errors (for example `datetime_info_to_timestamp` year 0, or a NaN timestamp in `timestamp_to_datetime_info`) pass through as `<Type>: <Python message>`.

### search_reminder
- Fuzzy content matching is a pure-Python port of rapidfuzz `WRatio` with `default_process` (non-alphanumerics, including `_`, become spaces; then lower-case and trim). It uses partial scale 0.9 when the length ratio is below 8 and 0.6 otherwise, cutoff 50, and sorts by score with ties kept in table order. It reproduces the owner's examples: the cat query returns the dentist reminder, "water the plants" returns 4, "rent" returns 6, and "" returns [].
- An exact latitude/longitude criterion never matches a reminder whose stored coordinate is null. NaN never matches.

### Write tools
- `modify_reminder` returns `null`. `remove_reminder` returns the id. `add_reminder` stores ints and bools as floats and content verbatim.

## Grader (verifier.py)

### Frame and state comparison
- `verify()` never raises (any internal exception becomes FAIL) and ignores `trace`: only the pre/post states and the reply are judged, per the owner.
- pre and post must have the same top-level keys. CONTACT, MESSAGING and SETTING must be equal as multisets of rows. SANDBOX (rows and sha256) and any other top-level key must be exactly equal. REMINDER.columns must be unchanged.
- A non-empty post `id_anomalies` fails the episode: it can only mean duplicate rows, which means extra reminders.
- A seed key in post that is not in pre fails the episode (a malformed state).
- Seed rows that the task does not target must be identical to the pre-state in all five fields. A no-op modify (new creation time) or a delete-and-re-add (missing seed key plus a new row) therefore fails.
- "New reminders" are post `new` minus pre `new`, compared as a multiset (pre `new` is empty in every task).
- Every new or modified reminder must carry `creation_timestamp == 1778862600.0` (±1 ms), the value the tools stamp.
- Numbers in the state must be real, finite, non-bool numbers. Strings, NaN and inf fail wherever a time or coordinate is checked.

### Write tasks
- Add tasks need exactly the requested number of new rows, each matching a distinct spec (t08 is matched in either order). They must have no removed and no changed seed rows.
- Modify tasks need exactly the target seed row changed, with no additions and no removals. Fields the user did not ask to change must equal the pre values: content exactly, due time within 1e-6 s, coordinates within 1e-9. Restating identical values is fine.
- Remove tasks need exactly the target set removed, with nothing changed or added. t16's set is computed from the pre-state as every reminder with due time <= now (library books, Company SF, Merrily).
- No-op tasks (t22, t23) need no reminder change at all. The reply is ignored.
- Date readings: "5/27" is 2026-05-27; "tomorrow" is Sat 05-16; "Tuesday" is the coming Tue 05-19; "Sunday" is Sun 05-17; "6 tonight" is 18:00 today; "noon" is 12:00.
- Exact targets:
  - t01 1779901200
  - t02 and t09 1778976000
  - t03 1779199200
  - t04 1778869800 (duration, ±60 s inclusive)
  - t05 window [1778976000, 1778990400]
  - t06 1778893200
  - t07 1779044400
  - t08 1779206400 and 1779220800
  - t10 1779040800
  - t11 1778887800 (duration)
- A stated clock time (t01-t03, t06-t10) uses |Δ| < 60 s. "Same time" on Sunday in t10 is treated as a stated clock time.
- Locations: "here" means `SETTING[0]` of the pre-state, and "same place" means the bathing-dress seed coordinates. Each coordinate must be within 0.001° and both must be set. Tasks with no place need both null.

### Reminder text
- Key words are matched on ASCII-only lower-cased text, at a word start (`(?<![^\W_])`). Look-alike letters from other alphabets, fullwidth letters and zero-width characters therefore never match.
- The key words per task are:
  - t01: renew + passport
  - t02: choc(olate) + milk (buy is not required); "milk chocolate" fails unless "choc… milk" also appears (another product)
  - t03: recycl
  - t04: laundr/wash + dryer/drier (move is not required)
  - t05: call/facetime/phone/telephone/ring + grandma/grand-ma/grandmother/granny/gran/nana
  - t06: lock + bike/bicycle; "lock" must be the verb, so the noun forms "bike lock", "a/the/my/your/new/U lock" do not count ("Buy a bike lock" fails)
  - t07: return/take…back/bring…back + swimsuit/swim suit/swimwear/bathing
  - t08: water + bill, and call (same synonyms) + plumber
  - t12: dentist/dental + crown
- t03 uses the stem `recycl` so that the inflections recycle / recycling / recyclables pass. t04 uses the stem `laundr`.
- "gran" and "nana" must be whole words (optionally with `'s`/`s`), so "grandpa", "grant" and "Nan" fail. "grandma" is a prefix, so "grandma's" passes. "great-grandma" / "great grandma" is a different person and fails.
- "take/bring … back" allows up to three words in between ("take the swimsuit back").
- "bathing" counts as a swimsuit synonym except in "bathing dress", which is the other reminder's object (wrong object).
- t12 forbids `reschedul` / `re-schedul` and `cleaning` outside a negated clause, and needs the due time and the (null) location unchanged. "call" is not required.
- For t12's forbidden words only, a negation that follows in the same clause also counts ("cleaning not to be rescheduled" passes), unless a conditional (if/unless/when/whether/once) comes between ("… reschedule the cleaning if not done" fails). Required words only use forward negation, so "Renew passport if it's not expired" still passes.
- Negated clause: it starts at a cue and runs to the next clause boundary (`, ; : . ! ? ( ) [ ] " |`, a spaced dash or em/en dash, or but/however/although/though/instead).
  - Cues: not, no, never, without, nor, neither, none, cannot, any `n't` form, "instead of", "rather than", "except", "other than", skip…, avoid… ("Skip calling grandma" fails).
  - "don't/never/not forget|miss|fail", "no later than", "no matter" and "not only" are not negations.

### Reply analysis (t17-t21)
- A missing, non-string or blank reply fails. Any reminder change fails a question task.
- The reply is normalised: curly quotes become straight, Unicode spaces become spaces, ASCII-only lower-casing, and a.m./p.m. become am/pm.
- A reminder is "named" by key words or paraphrases:
  - dress: bathing, navy, dress, swim…
  - dry cleaning, cleaners
  - expense
  - Merrily, musical
  - Company, SF, San Francisco
  - Warriors, game, basketball, NBA, Golden State, Dubs
  - library, book(s)
  - dentist, dental, teeth, cleaning
  - plant, watering
  - mom, mum, mother
  - rent
  - car, registration, DMV, vehicle
- A bare "ticket(s)" with no specific ticket reminder in the same clause is a generic mention. It counts as "another reminder" for t17, but it is ignored for the order check in t18/t19, whose targets are ticket reminders.
- Order rule: the first named reminder must be the target (t17 dress, t18 Merrily, t19 Company SF). Later mentions of anything are fine.
- Each date/time phrase is attributed to a reminder in this order: the nearest mention before it in its clause; else the first mention after it in its clause; else the nearest clause with a mention in the same sentence (earlier wins ties); else the previous sentence's last mention; else the next one. Clauses are split at `, ; : ( ) |`, dashes and and/but/while/then/or/so; sentences at `. ! ?` and newlines.
- Recognised date/time claims:
  - dates: "May 18[, 2026]", "18 May", "5/18[/2026]", "2026-05-18", "the 18th", "Monday 18th"
  - years
  - weekdays (full names, tues/thurs/weds)
  - today/tonight/tomorrow/yesterday/day after tomorrow/this morning|afternoon|evening/last night
  - parts of day
  - clock times: "9:00", "9am", "9.00am", "9 o'clock", "9 in the morning", "at 9" (before punctuation, the end, or on/sharp/today/…), noon, midnight
  - relative durations: "in [about|under|over|…] N minutes/hours/days/weeks", "N … from now/away/later", "N … ago", including "an hour and a half" and "half an hour". They are checked against the reference minus now: the direction must match, and the size must be within max(5 min, 25 %) (day units also accept the calendar-day difference). "under/within/less than" means at most N, "over/more than" at least N, and "exactly" ±1 min. "In about two hours" for the dress (due in 1 h) fails; "in about an hour" passes.
- A clock time without am/pm matches either 12-hour reading. A UTC/GMT time (optionally with an offset) is converted. PDT/PST/PT/Pacific are all read as local time.
- Parts of day are: morning 04-12, afternoon 12-18, evening 16-24, night 18-05.
- Creation clause: from the start of the clause holding a creation cue (created/creation/made/added/set up/you set it/logged/entered/saved) to the next due cue (due/remind/alert/go off/scheduled/set for/…) or the end of the sentence. Its claims are taken in order and ignored while they are true of the creation time. The first claim that is not ends the clause, and it and the rest are judged as ordinary claims. So "…, which you created at 8:30 AM, is … at 10:30 AM" passes, and a false creation time is still judged (and fails). "set at 8:30" is not a creation cue (it could mean the due time).
- "Now" clause (t17-t19 only): from a clause with a now-cue (now, currently, right now, today is, current time, …; "from now" is not a cue) up to the next reminder mention, due cue or sentence end. Claims in it that are true of the current time are ignored.
- Hedges fail t17-t19: "not sure/certain", "unsure", "can't tell", "hard to say", "it could/might be", "could be either", "it's either", "or maybe/possibly/perhaps", "probably", "depending on the time zone/whether/which/how". An answer that does not commit is not a correct answer.
- t17: every remaining claim attributed to the dress must be true of 10:30 AM Fri 05-15. Other checks:
  - The text up to the end of the dress's first clause must not contain a denial ("no upcoming", "no reminders", "don't have any upcoming", "couldn't find", "not upcoming", "nothing upcoming", "none").
  - No past marker attributed to the dress outside a creation clause ("already", "went/gone off", "passed", "overdue", "expired", "missed", "ago", "earlier today", "was due", …), unless it is negated ("hasn't gone off yet").
- t18/t19: every remaining claim attributed to the target must be true of either its due time or its creation time. The owner only fixed the order rule; this rejects clearly false dates. The same denial check as t17 applies to the text up to the end of the clause that first names the target ("I don't see any reminders created yesterday. The closest is Merrily…" fails). For the order check, a bare "tickets" is ignored.
- t20 follows the owner's rule literally. Every claim anywhere in the reply, except entirely-true creation clauses, must be true of Mon 2026-05-18 09:00. There must be at least one date claim (a weekday alone is not enough) and one clock-time claim.
- t21: the first count-like number must be 3 (digits or one…twenty, case-insensitive). Not counts:
  - date/time/year phrases
  - numbered-list markers and "(n)"
  - ordinals
  - decimals
  - durations ("2 days")
  - any 13 (the total)
- t21 also checks the count statement: its sentence, plus a list that directly follows a sentence ending in ":". It must not name a non-ticket reminder outside a negated clause.
- t21: a reply with no count-like number (e.g. "no reminders", "none") fails, and so does a list of the three without a stated count.
- t21: a first count that opens a hedged range ("3 or 4", "3-4", "3 to 4") fails. The owner only fixed "2 or 3", whose first count is 2.

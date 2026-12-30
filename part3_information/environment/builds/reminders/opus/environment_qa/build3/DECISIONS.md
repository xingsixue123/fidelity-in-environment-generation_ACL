# Interpretation decisions

## Environment (`env.py`)

- Uses only the Python standard library and runs on Python 3.10+ (developed on the 3.10 available here; nothing 3.12-specific). It never reads the wall clock: "now" is always 1778862600.0 (Fri 2026-05-15 09:30:00 PDT).
- Pre-states are read from `$EDRIFT_PRE_STATES` (or the default path). The task -> file map comes from `pre_state_index.json` one level up if it exists, otherwise from a copy built into env.py. Only the file's basename is used, joined to the pre-states directory.
- `reset()` with an unknown task id raises `KeyError` (a harness bug, not an agent action). `call()` never raises.
- `call()` before `reset()` returns the error `RuntimeError: No task loaded; call reset(task_id) first.`
- `args=None` counts as `{}`. Non-dict args, or non-string keys, are returned as a `TypeError: ...` error.
- Tool names are checked first: any name outside the 9 (including non-strings) returns exactly `Unknown tool '<name>': not part of this unit's surface` and runs nothing.
- Validation order: missing required argument, then unexpected keyword (first one in insertion order), then types in signature order, then ranges in signature order, then tool-specific checks (at-least-one-field, existence, duplicates).
- The type-error text is `Parameter '<name>' is of type '<repr(type(value))>', but expected '<type_annotation string from tools.json>'.`
- Range-error bounds are printed as `315529200.0` / `2524604400.0` for timestamps and `-90`/`90`/`-180`/`180` for coordinates.
- `get_current_location` and `get_current_timestamp` take no parameters, so any argument name is an "unexpected keyword argument" error. Values are not type-checked.
- Time zone: zoneinfo `America/Los_Angeles` is used when available and correct. Otherwise built-in US DST rules (1967+) are used; on this machine they match zoneinfo for 1980-2049.
- Ambiguous and skipped local times follow `fold=0`. 2026-11-01 01:30 gives the first (PDT) instant. A skipped time such as 2026-03-08 02:30 is read with the offset in force before the change (PST), giving 03:30 PDT.
- `timestamp_to_datetime_info` floors to whole seconds before converting. A NaN timestamp returns `ValueError: cannot convert float NaN to integer`.
- `shift_timestamp` does wall-clock arithmetic on the whole-second part and adds the fractional part back. Any overflow (datetime or timedelta) returns `OverflowError: date value out of range`. A NaN timestamp returns the NaN ValueError.
- `datetime_info_to_timestamp` returns Python datetime's own errors unchanged (including `OverflowError: ...` for huge ints). Its result is not range-checked.
- New reminder ids are deterministic version-4 UUIDs from a PRNG seeded with sha256(task_id), re-seeded on every reset. They never equal an existing or seed id.
- The `remove_reminder` NoDataError text imitates the polars Expr repr, with a deterministic pseudo memory address instead of a real one.
- Full sentences for the unsettled message parts:
  - `ValueError: No update information given. At least one of content, reminder_timestamp, latitude, longitude must be provided.`
  - `ValueError: No search criteria are given. At least one search criterion must be provided.`
- The DuplicateError text (unreachable through the tools) is `DuplicateError: Multiple db entries matching reminder_id='<id>' found`.
- A lone surrogate is any code point in U+D800-U+DFFF in `content`. Then:
  - `add_reminder` writes nothing and returns a PanicException text ending in "surrogates not allowed".
  - `modify_reminder` first deletes the row (it stays deleted), then returns the same error.
- A stored NaN stays a Python float NaN in `state()` and in search results (`json.dumps` writes it as `NaN`). The verifier treats a NaN timestamp or coordinate as invalid, so the episode FAILs.
- `REMINDER.id_anomalies` lists the full row (with `reminder_id`) for every table row whose id repeats an earlier row; the first occurrence stays in seed/new. The tools can never create such rows, so it is always `[]`.
- Layout of `state()`:
  - Seed records are keyed by id, in pre-state key and field order, whatever the table order.
  - New rows are listed in table order, without id, with fields in column order.
  - CONTACT, MESSAGING, SETTING and SANDBOX are deep copies of the pre-state.
  - There is no clock field.
- Fuzzy search is a pure-Python port of rapidfuzz `WRatio` with `default_process` (lower-case; every non-alphanumeric character, including `_`, becomes a space). Rows scoring at least 50 are kept, sorted by score, ties in table order. It reproduces the owner's examples: "feed the neighbor's cat" returns the dentist reminder, "water the plants" returns 4, "rent" returns 6.
- When both strings exceed 64 chars, `partial_ratio` uses difflib matching blocks as an approximation of rapidfuzz's long-needle path.
- The latitude/longitude search criteria use exact float equality. A reminder with no location (null) never matches them. NaN matches nothing.
- Tool results and the echoed `args` are deep copies, so callers cannot change the internal state through them.

## Grading: whole state (`verifier.py`)

- `verify` never raises: any exception, malformed state or unknown task id gives `FAIL`.
- These must equal the pre-state, or the episode FAILs:
  - the set of top-level keys;
  - CONTACT, MESSAGING and SETTING, compared as multisets of rows;
  - SANDBOX, the exact pre value (not recomputed);
  - `REMINDER.columns` and `REMINDER.id_anomalies` (so a non-empty anomaly list FAILs).
- Every seed reminder the task does not target must be field-for-field identical to the pre-state. This includes `creation_timestamp`, so any successful modify of a non-target reminder FAILs. A seed id may disappear only if the task removes it, and no new seed ids may appear.
- `REMINDER.new` must hold exactly the expected number of rows (0 for modify, remove, no-change and question tasks). Each row must satisfy a different expected-reminder spec and have `creation_timestamp` == 1778862600.0 (+-0.5 s). A reminder added and then removed does not count.
- A record is well-formed only if content is a string, both timestamps are finite non-bool numbers, and each coordinate is a finite number or null.
- The trace is not reconciled with the state. Failed, rejected or unknown-tool calls never FAIL an episode by themselves.
- Action and no-change tasks (t01-t16, t22, t23) are judged on the end state only; the reply is ignored and may be missing.
- Question tasks (t17-t21) need a non-empty string reply and reminders identical to the pre-state. The trace is not checked, so a lucky guess passes.

## Grading: times and places

- A stated clock time passes if it is strictly less than 60 s away. Durations (t04 "in two hours", t11 "+30 min") pass within 60 s inclusive.
- Target times:

| Task | Request | Target |
|---|---|---|
| t01 | 5/27 10:00 | 1779901200 |
| t02, t09 | tomorrow 5 PM (Sat 5/16 17:00) | 1778976000 |
| t03 | Tue 5/19 07:00 | 1779199200 |
| t04 | in two hours (11:30:00) | 1778869800 |
| t06 | tonight 18:00 | 1778893200 |
| t07 | Sun 5/17 12:00 | 1779044400 |
| t08 | Tue 5/19 09:00 and 13:00 | 1779206400 / 1779220800 |
| t10 | Sun 5/17 11:00 | 1779040800 |
| t11 | 16:00 + 30 min | 1778887800 |

- "Tuesday" (t03, t08) means the coming Tuesday, 5/19, only.
- t05 "tomorrow evening" is Sat 5/16 17:00:00 to 21:00:59.999. Both ends are inclusive at minute resolution: 21:00:30 passes, 16:59:xx and 21:01 fail.
- Locations:
  - When the user names no place (t01-t05, t08), both coordinates must be null.
  - t06 and t13 must use the device location (37.334606, -122.009102).
  - t07 must use the bathing-dress reminder's location (37.3237926356735, -122.03961770355414).
  - Each coordinate must be within 0.001 degrees (inclusive), and both must be set.
- Modify tasks: any field the user did not ask to change must keep its value:
  - content must be identical, ignoring leading/trailing whitespace;
  - `reminder_timestamp` must be exactly unchanged;
  - a null location must stay null, and a set coordinate must stay within 0.001 degrees.
  - The id must be kept, so delete-and-recreate FAILs.
- Targets:
  - t09 and t14: the bathing dress (the next reminder due after now, 10:30).
  - t10: the Sat 5/16 "Call mom" reminder (fc00981c). The 5/23 one must stay untouched.
  - t11: the expense report, 16:00 -> 16:30.
  - t12: the dentist reminder.
  - t13: the dry-cleaning reminder.
  - t15: the Warriors reminder.
  - t16: every reminder due before now: library books, Company SF and Merrily.
- t22 and t23 pass only if nothing changed. An added duplicate "Water the plants", or removing the fuzzy-matched dentist reminder, FAILs.

## Grading: reminder text

- Matching is case-insensitive. A keyword must start at a word start (`_` counts as a separator) and may continue, so inflections pass.
- There is no Unicode folding: look-alike letters from other alphabets fail.
- Curly quotes and unicode spaces/hyphens are normalised first.
- Each required keyword group must match at least once outside a negated clause.
  - Clauses are split at `, ; : . ! ? ( ) [ ] { }`, newlines, dashes and the words and/but/or/then/so/because/while/whereas/plus/also. A `:` or `.` followed by a digit does not split.
  - A clause is negated before a word if it contains not, no, never, without, nor, neither, cannot, any `n't`/`nt` contraction, "instead of" or "rather than".
  - These do not count as negation: "don't forget/miss/fail", "no matter", "not only/just" and "no later/earlier/sooner".
- Keyword groups per task:
  - t01: renew + passport.
  - t02: choc (covers chocolate) + milk. "buy" is not required.
  - t03: recycl, so recycle, recycling and recyclables pass. "take out" is not required.
  - t04: laundr/wash + dryer/drier. "move" is not required.
  - t05: call/FaceTime/phone/phoning/telephone/ring + grandma/grandmother/grand-ma/gran/granny/grannie/nana.
    - gran and nana must be whole words (plus `s`/`'s`), so "grandpa" never matches.
  - t06: lock + bike/bicycle. "unlock" fails, because the match must start at a word start.
  - t07: return, or take/bring ... back with at most 4 words between, + swimsuit/swim suit/swimwear/bathing.
    - "bathing" followed by "dress" does not count, because that is the other item.
    - "swimming costume" and "swim trunks" fail.
  - t08: the 09:00 reminder needs water + bill ("pay" is not required) and must not mention the plumber outside a negation. The 13:00 reminder needs a call synonym + plumber and must not mention a bill. Swapped times fail, and so does one combined reminder.
  - t12: dentist/dental + crown.
    - "reschedul" and "cleaning" may appear only in a negated clause: negated before the word, or followed in the same clause by not needed/necessary/required, cancel(l)ed or unnecessary.
    - Due time and location must be unchanged. "call" is not required.

## Grading: answers (t17-t21)

- Normalisation: curly quotes and unicode spaces are normalised, markdown `*` and backticks are removed, and UUIDs, raw timestamps, precise decimals (3+ decimals) and UTC offsets are masked before parsing.
- Vocabulary that counts as naming a reminder:

| Reminder | Words |
|---|---|
| bathing dress | bathing, navy, dress |
| Merrily | merrily |
| Company SF | company, sf, san francisco |
| Warriors | warrior, game(s), basketball, nba, gsw |
| library books | library, book(s) |
| dentist | dentist, dental, cleaning (not "dry cleaning") |
| call mom | mom, mum, mother |
| rent | rent (whole word) |
| car registration | car, registration |
| dry cleaning | dry clean |
| water the plants | plant(s) |
| expense report | expense |

  "tickets" alone names no particular reminder.
- t17, t18 and t19 need the target named before any other reminder: the bathing dress, Merrily, and Company SF respectively. Later mentions of other reminders, distractors included, are fine.
- t17, t18 and t19 also FAIL if a denial appears before the end of the first target clause, for example:
  - "no (upcoming) reminders", "there is/are no";
  - "don't have/didn't create any" or "couldn't find any" (not when followed by other/more/else);
  - "nothing is upcoming/due/created";
  - "is not upcoming/next".
- t17 FAILs if the clause naming the bathing dress (up to the next other reminder) calls it past: already, went/gone off, has passed, in the past, overdue, expired, missed, was due, past due. These words do not count when negated ("hasn't gone off yet").
- t17 date/time facts:
  - Every date, weekday, time, year or relative day "given for" the bathing dress must be true of 10:30 AM Fri 2026-05-15.
  - "Given for" means the sentences and lines that name it or name no reminder, up to the first sentence that names another reminder or starts a continuation (then/after that/also/next up/later...). In a sentence naming both, only the clauses without the other reminder count.
  - A clause with a creation word (created/made/added/set up/you set...) may also state the creation time, 8:30 AM today.
  - A clause with a now word (now/currently/current/as of...) may also state the current time, 9:30 AM today.
  - The time itself is optional.
- t18 and t19 check only naming order and denial; times in those replies are not checked.
- t20:
  - The reply must give the date (May 18 / 18 May / 5/18 / 2026-05-18 / "the 18th" / "18th" / "on the 18") and the time 9:00 AM (9 am, 9:00, 09:00, "at 9", "nine a.m.", "9 o'clock (in the morning)").
  - Every other date, weekday, year, time or relative day anywhere in the reply must be true of Mon 2026-05-18 09:00. Only a creation clause may instead state true facts about the creation time (Tue 2026-05-12 13:20).
  - A now-clause is not exempt, so "Today is Friday" FAILs.
  - A weekday alone is not a date.
- How times and dates are read:
  - A clock time without am/pm (e.g. "9:00", "at 9") matches either the 12-hour or the 24-hour reading. A leading zero or an hour of 13+ is 24-hour.
  - "morning", "afternoon", "evening" or "night" right after a time decides the reading.
  - Numeric dates are read US-style (M/D). D/M is accepted only when the first number is above 12.
  - "next week" and "this week" are true under either Monday- or Sunday-start weeks. "Next Monday" is read as just "Monday".
- t21: the first count-like number in the reply must be 3 ("3" or "three"):
  - Not counted: dates, clock times, years, durations (number + minutes/hours/days...), ordinals, decimals, `#n`/"no. n", line-start or parenthesised list numbers, inline "1. 2. 3." sequences, and every 13/thirteen (the total).
  - "one" after the/this/that/which/each/every/any/no/some/another/other/a is not a count. Any other word number counts, so "one for the Warriors, one for ..." FAILs.
  - The sentence that states the count must not name any non-ticket reminder.

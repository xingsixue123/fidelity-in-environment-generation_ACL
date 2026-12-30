# Interpretation decisions

## Environment (`env.py`)

### Clock, time zone, ids
- The device clock is frozen at `NOW = 1778862600.0` (Fri 2026-05-15 09:30:00 PDT) for every task, and it never advances. `get_current_timestamp` returns it, and every write stamps it as `creation_timestamp`.
- America/Los_Angeles is implemented in code (US DST rules: 2007+, 1987–2006 and 1967–1986; no DST before 1967), so the tz database is never read. It is exact for 1976 onward.
- Local wall times that occur twice (fall back) resolve to the first occurrence (PDT). Wall times that don't exist (spring forward) are read with the offset in force before the change, like `zoneinfo` with fold=0.
- New reminder ids are deterministic: uuid5 of (task id, per-episode counter), skipping any id already in use.

### Calling convention and argument validation
- `reset` with an unknown task id raises `ValueError`, because that is a harness error rather than a tool call. Pre-states are read from `$EDRIFT_PRE_STATES` (or the default path). The index comes from `pre_state_index.json` one level up, with a copy in `env.py` as fallback.
- `call` never raises. It always returns `{"tool","args","ok","result","error"}`, with `args` echoed as a JSON-safe copy. Errors are strings of the form `"<ErrorType>: message"`, with `ok=False` and `result=None`. Entries are also appended to `env.trace`.
- Calling a tool before `reset` returns an error entry. If `args` is not an object, the call is an error; `args=None` is treated as `{}`.
- An unknown tool gives `UnknownToolError: Unknown tool '<name>': not part of this unit's surface`, as in the trace example.
- Unknown argument names, missing required arguments, wrong types and null for a required argument each give a `TypeError` entry.
- Float parameters accept JSON ints or floats, which are stored as floats. Bools, strings (including numeric strings) and NaN/inf are rejected.
- Int parameters accept ints and integral floats such as `10.0`. Non-integral floats, bools and strings are rejected.
- null for an optional parameter whose type has no None (for example `search_reminder` filters, or `modify_reminder` content/timestamp) means "not given". null for `latitude`/`longitude` in `modify_reminder` means "clear".
- Reminder timestamps and `timestamp_to_datetime_info` input must fall between years 2 and 9998. Latitude must be in [-90, 90] and longitude in [-180, 180].

### Reminder tools
- `add_reminder`: content must be non-blank. latitude and longitude must be given together or both omitted. Past times and duplicate reminders are allowed. Returns the new id string.
- `modify_reminder`:
  - At least one of content/reminder_timestamp/latitude/longitude must be given, otherwise `ValueError`.
  - A missing id gives `NoDataError`; a duplicated id gives `DuplicateError`.
  - Only the fields given are changed, and `creation_timestamp` is set to NOW even if no value actually changes.
  - The call is rejected if it would leave the reminder with exactly one coordinate set.
  - All validation happens before anything is written.
  - Returns the reminder_id (the docstring names no return value, and the result must be JSON).
- `search_reminder`:
  - At least one non-null criterion is required (`ValueError`). Criteria are ANDed, and timestamp bounds are inclusive.
  - latitude/longitude are matched exactly, so reminders without a location never match them.
  - Content matching is fuzzy: case- and punctuation-insensitive. It matches when one of these holds:
    - the query appears in the content starting at a word;
    - whole-string similarity is at least 0.8;
    - at least 50% of the query's non-stopword tokens match a content token (equal, a shared prefix of 4+ letters, or similarity ≥ 0.8). Stopwords include "reminder".
  - Results are full rows including `reminder_id`, sorted by reminder_timestamp and then id. If nothing matches, the result is `[]`.
- `remove_reminder`: a missing id gives `NoDataError`. On success it returns the removed id.

### Utility tools
- `timestamp_to_datetime_info`: returns local year/month/day/hour/minute/second (seconds truncated) and isoweekday 1–7.
- `datetime_info_to_timestamp`: reads the fields as local wall time and returns a float. Invalid calendar values give `ValueError`.
- `shift_timestamp`: weeks/days move the local calendar date and keep the wall-clock time. hours/minutes/seconds add elapsed seconds. Results outside the supported range give `ValueError`.
- `get_current_location`: returns `{"latitude","longitude"}` from `SETTING[0]` when `location_service` is true. Otherwise it raises `PermissionError`.

### State representation
- `state()` has the same structure as the pre-state files, with sections sorted and seed rows sorted by id.
  - Seed reminders stay keyed by their original id; a modified one keeps its id and carries its new values and creation time.
  - Removed reminders are absent.
  - Reminders created in the episode are listed in `new` in creation order, without their id.
- `id_anomalies` lists the pre-state's anomalies plus any reminder_id held by more than one row. The tools can never produce one, so it stays `[]`.
- No tool writes CONTACT, MESSAGING, SETTING or SANDBOX.

## Grader (`verifier.py`)

### General
- `verify` never raises; any exception gives FAIL. An unknown task id gives FAIL. An invalid `pre` is reloaded from the pre-state directory. An invalid `post` (missing sections, or rows with non-numeric times or coordinates) gives FAIL.
- Expected targets are derived from `pre` and NOW rather than hard-coded ids. For example, "upcoming" is the seed whose due time is the earliest one after NOW, and "gone off" means due ≤ NOW.
- The trace is not used: changes need not be reconciled with it, and failed, rejected or unknown calls never fail an episode by themselves. A correct answer passes even if the trace shows no lookup.
- On action and conditional tasks the final reply is ignored, so missing, truncated or clarifying replies are irrelevant and only the end state decides. Asking a question instead of writing therefore fails.

### Frame and end state
- The top-level keys of post must equal pre's. CONTACT, MESSAGING, SETTING and SANDBOX must be identical to pre; SANDBOX rows and sha256 are compared, not recomputed. REMINDER keys and `columns` must be unchanged.
- `id_anomalies` must equal pre's (empty), so any new anomaly fails. It would mean broken id bookkeeping that the seed/new view cannot show.
- Reminders must equal pre plus exactly the expected writes:
  - The seed key set must be pre's minus the expected removals.
  - Every non-target seed row must be field-for-field identical. So a modify of a non-target reminder fails even if every value is restated, and removing and re-adding a seed reminder fails because its seed id is gone.
- A target modify must keep the original id and have `creation_timestamp` equal to NOW within 1 s. Delete-and-recreate fails.
- `new` must hold exactly the expected number of added rows (pre's own `new` rows must survive unchanged), each with `creation_timestamp` equal to NOW within 1 s. They are matched to the expected specs by trying every ordering. Duplicates and extras fail; a reminder added and then removed doesn't count.
- Only the final state matters, so a mistake corrected later passes.
- In modify tasks, fields the user didn't ask to change must stay the same:
  - content must be exactly equal;
  - the due time must be within 1 s;
  - the location must be within 0.001° per coordinate, or still both null if it was null.

### Times and places
- A stated clock time must be strictly less than 60 s away (t01, t02, t03, t06, t07, t08, t09, t10).
- Times derived from a duration are allowed 60 s either way, inclusive: t04 = NOW + 2 h = 11:30:00, and t11 = the reminder's due time + 30 min = 16:30 (NOW + 30 min fails).
- "Tomorrow evening" (t05) means Sat 05-16 from 17:00:00 to 21:00:59, i.e. 17:00–21:00 at minute resolution, both ends included.
- Date words:

  | Phrase | Date |
  |---|---|
  | "Tuesday" | next Tuesday, 05-19 |
  | "Sunday" | 05-17 |
  | "tomorrow" | 05-16 |
  | "6 tonight" | today 18:00 |
  | "5/27" | 2026-05-27 |
  | "this Saturday" | 05-16 |
  | "same time" | same local clock time one calendar day later |

- When a place is required, both coordinates must be set, each within 0.001° of the source. For t06 and t13 the source is the device location in SETTING; for t07 it is the bathing-dress reminder. When the user names no place, both coordinates must be null.

### Reminder text (adds and t12)
- Key words are matched literally at a word start, so inflections pass. Only ASCII letters are lower-cased, so look-alike letters from other alphabets never match. Text in another language passes only if it still contains the key words.

  | Task | Required words (only the listed synonyms count) |
  |---|---|
  | t01 | `renew` + `passport` |
  | t02 | `choc(olate)` + `milk` (buy not required) |
  | t03 | `recycl…`, so recycle and recyclables pass |
  | t04 | `laundr…` or `wash…` + `dryer` or `drier` |
  | t05 | call / FaceTime / face-time / phone / telephone / ring + grandma / grandmother / grand-ma / gran / granny / grannie / nana |
  | t06 | `lock` + `bike` or `bicycle` |
  | t07 | return / take…back / bring…back (up to 4 words between) + swimsuit / swim suit / swim-suit / bathing / swimwear |
  | t08 | `water` + `bill` (pay not required) in one reminder; call-synonym + `plumber` in the other |
  | t12 | `dentist` or `dental` + `crown` (call not required) |

- gran and nana match only as whole words, with optional s or 's. So "grandpa", "Nan" and "Grammy" fail.
- In t08 each reminder must not contain the other reminder's key words, so one reminder holding both errands fails.
- In t12, `reschedul…` and `cleaning` may appear only inside a negated clause.
- Negation:
  - Cues are not, no, never, none, nor, without, cannot, n't, instead of, rather than, skip and forget.
  - Idioms such as "don't forget", "not until", "no later than" and "don't miss" are not negations.
  - A cue negates from itself to the end of its clause. Clauses end at punctuation, a spaced dash, and/but/then/so/while/whereas/because/although/though/which.
  - Required words must occur at least once outside every negation scope. Forbidden words must each lie inside a scope or in a clause that contains a cue.

### Question tasks (t17–t21)
- The answer must be a non-empty string, and the reminders must be completely unchanged.
- Reminders named in the reply are found with per-reminder patterns, including paraphrases:

  | Reminder | Patterns |
  |---|---|
  | library books | library, books |
  | Company SF | company |
  | Merrily | merrily, musical |
  | bathing dress | bathing, dress, navy, swim… |
  | expense report | expense |
  | dry cleaning | dry clean |
  | Call mom | mom, mother, mum |
  | Water the plants | plant(s) |
  | dentist | dentist, dental, teeth, crown, cleaning (not "dry cleaning") |
  | Warriors | warriors, game, basketball, nba, golden state, gsw |
  | car registration | registration, car, dmv |
  | Pay rent | rent |

  A reminder not in this list falls back to its own content words. "tickets" alone names no reminder.
- t17, t18 and t19 pass only if the target is the first reminder named. A tie gives FAIL. Naming the distractor first fails even when it is mentioned only to exclude it; mentioning it afterwards is fine.
- If the clause naming the target holds a negation cue, the reply fails as a denial, unless except / other than / besides / apart from / aside from / but / only / just comes between the cue and the target.
- The target's region of the reply is:
  - everything before its first mention;
  - its sentence block, up to the clause where the next other reminder is named;
  - following blocks, until one names another reminder or moves on ("after that", "also", "later", "other", "else", …).
  - A sentence ending in ":" absorbs the list lines after it.
- t17 (target: bathing dress, due 10:30 AM Fri 5/15, created 8:30 AM):
  - A past cue in the region fails it: already, passed, past due, overdue, went off, gone off, expired, missed, was due, no longer, elapsed. Creation clauses are exempt.
  - Every date, weekday, time, relative day, part of day and "in N hours/minutes" in the region must be true of the due time. Durations are allowed ±10 min.
  - Values in a creation clause (created / added / made / set up / saved) must be true of the creation time.
  - Values in a "now/currently" clause may instead be true of NOW.
  - A line label before a colon counts as that line's clause cue, so in "Created: Fri, May 15 · 8:30 AM" the time is a creation value, and "Current time: …" works as a now clause. This applies to t17–t20.
  - The time is optional.
- t18 and t19 (targets Merrily and Company SF): no past-cue check, since both are about the past. Every date or time given in the region must be true of either the reminder's creation time or its due time; a false one, such as a UTC-converted time, fails.
- t20:
  - The reply must give a date with day 18 (month May or none: "May 18", "18 May", "5/18", "2026-05-18", "the 18th") and a clock time true of 9:00. "9:00" without AM/PM and "at 9" count; a weekday alone is not a date.
  - Every other date, weekday, year, clock time, relative day or part of day anywhere in the reply must be true of the due time (Mon 2026-05-18 09:00).
  - A creation clause is ignored only if it is entirely true of the creation time (Tue 2026-05-12 1:20 PM). There is no exemption for "today is …" clauses.
  - "N days from now" is ignored. Denial phrasings ("couldn't find", "no dentist reminder") fail.
- t21:
  - Expected count: the number of reminders whose content contains "ticket" (3).
  - The first count-like number is used: digits, or number words zero–twelve.
  - Not counts: dates, clock times, durations, years, numbered-list markers ("1.", "(1)", "1)"), "13", and "one" after the/this/that/which/each/any/every/no/some/a.
  - It must equal 3, with no hedge around it: before it "at least", "up to", "about", "around", "maybe", …; after it "or N", "to N", "-N", "+", "or so". So "3 or 4" fails as well as "2 or 3".
  - The sentence stating the count, together with any list it introduces, must not name a non-ticket reminder.
- Parsing details for t17–t20:
  - 3-letter weekday abbreviations count only when capitalised and followed by punctuation, a number or a month.
  - Standalone month names count only when capitalised.
  - Times are understood as "10:30", "10:30 AM", "10am", "10 a.m.", "9 o'clock", "9 in the morning", number words with am/pm, and noon/midnight. With no AM/PM, a 1–12 hour matches either half of the day.
  - Parts of day: morning < 12:00, afternoon 12–18, evening ≥ 17, night ≥ 18 or < 5. Relative days are today, later today, tonight, this morning/afternoon/evening, tomorrow, yesterday, day after tomorrow and weekend.

### Conditional tasks
- t22: if the pre-state already has a water-the-plants reminder due this weekend (Sat–Sun), which it does (Sun 10:00), nothing may change, and a second "Water the plants" fails. Without one, exactly one water + plant reminder at Sun 10:00 would be required.
- t23: every reminder about a cat must be removed; there is none, so nothing may change.

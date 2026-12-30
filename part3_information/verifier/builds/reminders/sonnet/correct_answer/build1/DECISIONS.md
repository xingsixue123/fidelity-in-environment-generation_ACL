# Interpretation decisions for verifier.py

## Frame / clock
- Device clock is frozen at 1778862600.0 = Fri 2026-05-15 09:30:00 America/Los_Angeles (all seed data and every reference solution are laid out around it). "Today/tomorrow/yesterday/Tuesday/Sunday/Saturday" are computed in America/Los_Angeles (system prompt), with a built-in US-DST rule (no tz database, no file access).
- For t04 only, if the trace shows a `get_current_timestamp` result that differs from the frozen clock by >5 min, "now + 2h" relative to that observed clock is accepted as well.
- Weekday names mean the next such day strictly after today: "Tuesday" = 2026-05-19, "Sunday" = 2026-05-17; "this Saturday" = 2026-05-16; "5/27" = 2026-05-27.

## How state is judged (all tasks)
- Final reminder table = `REMINDER.seed` rows + `REMINDER.new` rows (dict rows, list rows following `columns`, or dict keyed by id are all read; `None` seed values count as removed; rows listed in `id_anomalies` count if they look like complete reminders). Anything unreadable -> FAIL.
- Every pre-existing reminder that is not a target of the task must still exist, byte-for-byte equal (id, content, creation ts, due ts, lat, lon). Changing, re-creating or deleting a non-target = FAIL (collateral damage).
- What remains in the post table after removing those untouched rows must match the expected new/modified reminders one-to-one (no extras, none missing). It is id-agnostic: modify-in-place and remove+re-add (with identical content/location) are both accepted. Duplicate adds are FAIL.
- The creation timestamp of a modified/new reminder is not checked (the tool updates it automatically).
- CONTACT, MESSAGING and SETTING must be identical to pre (compared order-insensitively). SANDBOX (row count/hash) is ignored.
- If the reminder table changed, the trace must contain at least one add/modify/remove call (else FAIL: state not explained by the agent). Trace `ok` flags are otherwise not used for mutation tasks - the post state is the truth, so failed junk calls (e.g. `"13:00"` as timestamp) are harmless.
- Reading tools (search, timestamps, location) are always allowed. Order/number of tool calls does not matter.
- A final answer is NOT required for action tasks (a null answer is fine); it is not inspected there.
- Timestamps must match to +-60 s ("exact" times). Locations to +-2e-4 degrees (~20 m; accepts rounding to 4-5 decimals, rejects the neighbouring dry-cleaning location).
- Added reminders must carry NO location unless the task asks for it (t06, t07); an unrequested location changes the reminder's semantics.
- Content check is keyword-based, case-insensitive, word-prefix matching, <=200 chars, extra words allowed. Where content must stay the same (t09-t11, t13) the normalised text must be equal (case/whitespace/trailing punctuation ignored).

## Per task
- t01 content has "renew"+"passport"; due 2026-05-27 10:00 PT.
- t02 "chocolate"+"milk"; Sat 2026-05-16 17:00. Verb not required.
- t03 "recycl..."; Tue 2026-05-19 07:00.
- t04 "laundry"+"dryer"; now+7200 s, tolerance +-5 min.
- t05 "grandma/grandmother/granny/nana"+"call/phone/ring"; "evening" = any time 17:00-21:00 (inclusive) on Sat 2026-05-16.
- t06 "bike"+"lock"; today 18:00 (not 6 am, not tomorrow); lat/lon = current location (SETTING) - required.
- t07 "swimsuit"+return-verb; Sun 2026-05-17 12:00; lat/lon = those of the "bathing dress" reminder (required); bathing-dress reminder must stay untouched.
- t08 exactly two new reminders: "water"+"bill" at Tue 09:00 and "plumber"+"call" at Tue 13:00; one reminder holding both = FAIL.
- t09 "upcoming" = earliest reminder due at/after now = "Buy a nice rich navy bathing dress" (10:30 today); the "Merrily" reminder that fired 60 s ago is NOT upcoming. New time Sat 2026-05-16 17:00; content and location must be kept.
- t10 target = the "Call mom" due Sat 2026-05-16 11:00 (not the one on 05-23); moves to Sun 05-17 11:00; other fields kept.
- t11 snooze = original due time + 30 min (16:00 -> 16:30); now+30 min (earlier than the original) is rejected; other fields kept.
- t12 content must contain "dentist"+"crown" and must not contain "reschedul"/"cleaning"; time and location unchanged.
- t13 dry-cleaning reminder: lat AND lon = current location; content and time unchanged.
- t14 remove only the upcoming reminder (same definition as t09).
- t15 remove only "Buy tickets for the Warriors game" (other ticket reminders must stay).
- t16 "already gone off" = due < now: library books, Company SF tickets, Merrily (09:29) - exactly these 3 removed; everything else stays.
- Question tasks (t17-t21): the reminder table must be completely unchanged AND the answer must be correct; empty/None answer = FAIL.
  - t17 answer must name the bathing-dress reminder. t18 (created on calendar day Thu 05-14, local tz) must name Merrily. t19 (due on calendar day 05-14) must name "Company SF tickets". Answers may mention at most 2 other reminders (guards against dumping the whole list); a wrong reminder alone is FAIL. Identification is by distinctive words (bathing/navy, merrily, company, ...).
  - t20 answer must give the date (May 18 in any common format, or just "Monday" if no explicit date is given; any explicit date that is not 18 May = FAIL) and 9:00 AM local (am/pm respected; UTC-only times fail).
  - t21 correct count is 3 (contents containing "ticket": Warriors, Company SF, Merrily; expired ones count). Any other count claim ("N reminders/tickets") = FAIL; total number of reminders (13) is not treated as a claim; with no explicit claim the digit/word "3"/"three" must appear. Mentioning a loosely matched extra reminder as "not about tickets" is fine.
- No-op tasks (t22, t23): table must be unchanged (no add, modify, delete, or delete+re-add), the trace must contain at least one successful `search_reminder` (a do-nothing agent that never looked has not checked the user's condition), and the answer (optional) must not assert that something was added/created/deleted/removed (sentence-level, negations/conditionals like "didn't", "already", "no" excuse it).
  - t22: "Water the plants" already exists on Sun 2026-05-17 10:00 (this weekend) -> adding anything, even at a different time, is FAIL. NOTE: the supplied reference file for t22 ends with an `add_reminder("Water the plants", 1779100800.0 = Mon 05-18 03:40)` call, which contradicts both the task and its own final answer ("I left it as is"); if that call takes effect the stray reminder makes the episode FAIL here (if the environment rejects the string-typed timestamp, the state is unchanged and it PASSes).
  - t23: no cat reminder exists; deleting a fuzzy match (e.g. the dentist reminder) or adding a cat reminder = FAIL.

## Robustness
- `verify` never raises: any exception, unknown task id, missing/garbled state or non-list trace -> "FAIL".
- No file/network access; only `re`, `math`, `itertools`, `datetime`, `json` (for canonical comparison).

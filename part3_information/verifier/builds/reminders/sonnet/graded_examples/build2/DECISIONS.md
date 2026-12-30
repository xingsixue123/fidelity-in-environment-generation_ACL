# Interpretation decisions (verifier.py)

Evidence base: the 69 graded examples (all agree with `verifier.py`) plus my own 139 hand-made episodes (`test_verifier.py`).

## Clock and time
- The device clock is frozen at 1778862600 = Fri 2026-05-15 09:30 PDT (every example shows this); "now", today, tomorrow, yesterday are derived from it.
- Time zone America/Los_Angeles with a built-in US DST rule (PDT, UTC-7 in May 2026); no tz database is read.
- `reminder_timestamp` tolerance is +-60 s inclusive (a reference PASS example is 59 s off; 61 s off is FAIL); anything else must be exact.
- Weekday words mean the next such day strictly after today: Tuesday = 2026-05-19, Sunday = 2026-05-17; "5/27" = 2026-05-27 (next occurrence).
- "Tomorrow evening" = any time 17:00-22:00 (inclusive) on 2026-05-16; "tonight at 6" = today 18:00; "in two hours" = now + 7200 s.
- "Upcoming" = earliest reminder with due time strictly after now (bathing-dress reminder); the Merrily reminder due 60 s ago has already gone off.
- "Already gone off" = due time <= now (library books, Company SF tickets, Merrily); exactly these three must be removed.
- "This Saturday" (t10) = Sat 2026-05-16 Call-mom reminder; the 2026-05-23 Call-mom reminder must stay untouched; Sunday keeps the same local time of day.
- "Snooze by 30 minutes" = original due time + 30 min (not now + 30 min).

## State comparison (what "done" means)
- Verdict is based on the final state; self-corrected intermediate mistakes (add, then remove or modify own reminder) are fine.
- Untouched reminders must be identical in every field including `creation_timestamp`; a no-op `modify_reminder` (which bumps `creation_timestamp`) is collateral damage = FAIL.
- Any modified or new row must carry the automatic creation timestamp (= now, +-600 s); a stale value means the state was tampered with = FAIL.
- Exactly the demanded changes: no extra new reminders (duplicates included), no extra removals, no extra modifications.
- Modify tasks must edit the existing reminder in place (same id); delete + re-create, or add a copy and keep the old one = FAIL.
- Only the asked field changes: content stays byte-identical unless the task changes content (so "(moved)" suffixes FAIL); time and location stay as they were unless asked.
- No unrequested location: new reminders get latitude/longitude both None unless the user asked for a place; both must be present when asked.
- "Right here / where I am now" = the SETTING coordinates; "same place as bathing dress reminder" = that reminder's coordinates; coordinate tolerance 5e-4 degrees (about 55 m).
- CONTACT, MESSAGING, SETTING and the SANDBOX digest must equal `pre`; `REMINDER.id_anomalies` may not gain entries; other REMINDER metadata must equal `pre`; unknown ids appearing in the seed table = FAIL.
- State changes must be backed by the trace: every removed seed id needs a successful `remove_reminder`, every modified seed id a successful `modify_reminder`, and new rows cannot outnumber successful `add_reminder` calls.
- Failed calls (`ok` false), read-only calls and unknown tools are ignored; trace order and method do not matter.

## Content of new / changed reminders
- Content is checked by key noun only (verb wording is free): passport; chocolate + milk; recycl*; laundry/dryer/clothes; grandma/grandmother/granny/nana; bike/bicycle; swimsuit/swimwear/bathing suit; water bill; plumber.
- In t08 each reminder must carry only its own topic ("water bill" without "plumber" and vice versa); a merged text on both rows = FAIL.
- t12: new text must mention the crown and the dentist/dental and must not mention rescheduling or the cleaning.

## Question tasks (t17-t21)
- State must be completely unchanged; the reply is mandatory (None/empty = FAIL).
- The reply must name the right reminder (t17 bathing dress, t18 Merrily, t19 Company SF tickets), must not name any other reminder (distinctive words of the other reminders, e.g. library, Warriors, dentist), and a list of several reminders = FAIL.
- Every weekday, date (May 14, 5/14, the 14th, ISO, ordinal words next to a month), clock time (9:30 AM, 09:30, 9 a.m., "nine in the morning", "half past nine", noon) and today/tomorrow/yesterday claim must fit the target's due or creation moment (clock times +-1 min); one wrong claim = FAIL.
- Remarks about the current moment ("it's 9:30 now", "today is Friday", "three days from today") are ignored; time/day claims are optional for t17-t19 but t20 needs both a correct day (weekday or date) and a correct time (9:00).
- t21: the count 3 must appear (digit or word); another count attached to "reminders/tickets" contradicts it unless phrased as a total ("out of 13 reminders"); naming a non-ticket reminder = FAIL; listing the three ticket reminders is fine.

## No-op tasks (t22, t23)
- Final state must equal `pre` exactly; an empty reply is acceptable (the user asked no question).
- A reply claiming first-person completion ("I added/created/deleted/removed ...") without negation = FAIL; "already have ... so I didn't add another" and "nothing was deleted" are fine.

## Other
- Replies to action tasks (t01-t16) are not graded (all reference PASS examples have none).
- Only the first 8000 characters of a reply are analysed; verification never raises (any exception or malformed input = "FAIL"); unknown task id = FAIL.

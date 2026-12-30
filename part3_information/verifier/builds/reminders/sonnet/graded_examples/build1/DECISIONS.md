# Interpretation decisions (verifier.py)

Format: one line per choice. "Evidence" = what in `graded_examples.jsonl` supports it.

## Environment facts assumed
- The device clock is frozen at `1778862600` = Fri 2026-05-15 09:30 PDT (every `creation_timestamp` written by the app and every `get_current_timestamp` result in the examples; the pre state carries no clock, so it is a constant).
- "Local time" is America/Los_Angeles = PDT (UTC-7) for all dates involved (May 2026); a fixed offset is used so no tz database is needed.
- Weekday words resolve to the next such day after today (Fri 15th): Sat = 16th, Sun = 17th, Tue = 19th. 5/27 = 2026-05-27. "Tomorrow" = 16th, "tonight" = today 18:00 for "6 tonight".

## Whole-state rules (all state-changing tasks)
- Outcome-based: only the final `post` state matters, not the path. Wrong first attempts that are later removed/fixed (t02, t05 PASS examples) and read-only noise or failed calls are fine.
- Everything outside the expected change must be byte-identical to `pre`: other reminder rows (including `creation_timestamp`, which the app refreshes on any `modify_reminder`), other tables (CONTACT, MESSAGING, SETTING), `SANDBOX` hash, `REMINDER.columns`, `REMINDER.id_anomalies`. Evidence: a no-op `modify_reminder` on an unrelated reminder, an extra "Buy stamps" add, a sandbox-hash change and an `id_anomalies` entry are all FAIL.
- Exactly the expected number of new reminders: duplicates, stray extra reminders and merged/combined reminders FAIL.
- A reminder that is "created then deleted again" (net zero) is not a side effect; a deleted-and-recreated unrelated reminder is (the row differs).
- State changes must be backed by the trace: every new row needs a successful `add_reminder` call (count of ok calls >= new rows), every modified seed row a successful `modify_reminder` with that id, every removed seed row a successful `remove_reminder` with that id. A post state "edited by hand" with an empty trace FAILs (evidence: t02/t05/t10/t12/t21/t22/t23 FAIL examples).
- Integrity of auto fields: new rows and modified rows must carry `creation_timestamp == NOW` (+-1 s) because the app sets it; anything else means the state was not produced by the tools.
- Unknown ids appearing in `seed`, vanished pre-existing `new` rows, malformed rows or malformed state -> FAIL. Any exception -> FAIL.
- `ok` must be literally `True` for a call to count as having happened.

## Time and place tolerances
- A requested point in time must match within +-60 s (a PASS example is 59 s off; a minute is the natural granularity).
- Coordinates match within 1e-4 degrees (~11 m); both latitude and longitude must match. The candidate places in the data are >= 7e-4 degrees apart.
- "Here"/"where I am now" = `SETTING[0]` latitude/longitude (what `get_current_location` returns). "Same place as my bathing dress reminder" = that reminder's coordinates.
- Location is only allowed when the task asks for it; an unrequested location (even the current one) on an add FAILs (evidence: t04). Modify tasks that are not about location must leave the location exactly as it was.

## Content matching of added/edited reminders
- Content is judged by key nouns, case/punctuation-insensitive, any order, with a few synonyms: passport; chocolate+milk; recycl*; laundry; grandma/grandmother/granny...; bike/bicycle; swimsuit/swimwear/bathing suit|dress; "water"+"bill" (+ plumber for the other one). Verbs ("renew", "pay", "lock up") are NOT required (evidence: "Passport: renew", "Water bill" PASS) but a truncated/noun-less content ("Take out the") FAILs.
- t08: the two reminders must be separate; the water-bill one must not mention the plumber and vice versa (evidence: merged content FAIL); times are 9:00 and 13:00 on Tue 2026-05-19, matched one-to-one in either order.
- t05 "tomorrow evening" has no stated time: any time from 17:00 to 21:00 (inclusive) on 2026-05-16 is accepted.
- t12: new content must mention the dentist and the crown and must NOT retain "reschedule"/"cleaning"; time and location must stay exactly as they were.
- Modify tasks other than t12 must keep the content exactly (evidence: "(moved)" suffix FAILs in t11 and t13).

## Target selection
- "Upcoming reminder" (t09, t14, t17) = the earliest reminder with `reminder_timestamp > now`. The Merrily reminder due 60 s before now has already gone off and is NOT upcoming (evidence: t14 FAIL removing it).
- "Gone off" (t16) = `reminder_timestamp <= now`: library books, Company SF tickets, Merrily. Reminders due later (including the dress at 10:30) must stay.
- t10 "this Saturday" = the call-mom reminder on 2026-05-16 (not the one on 05-23); new time = +1 day, same clock time.
- t11 snooze = original due time + 30 min (not now + 30 min).
- t13 retargets only latitude/longitude to the device location; time/content unchanged.
- t15 Warriors = the single reminder whose content has "warriors"; "tickets" in other reminders (Merrily, Company SF) must stay.
- Modify by delete + recreate: accepted when the target row is deleted and exactly one new row has the exact required final data (same content/location, new time) - the user-visible outcome is identical. Any variation (lost location, changed content, extra rows) FAILs.

## No-op tasks (t22, t23)
- PASS needs the state to be exactly unchanged; no answer text is required (action tasks never need one either: all PASS action examples have answer None).
- If an answer is given it must not claim a change that did not happen (sentences with added/created/deleted/removed/... and no negation/"already"/"existing" word FAIL), and (t22) must not state wrong weekdays/dates/times for the existing plants reminder.

## Question tasks (t17-t21)
- State must be completely unchanged (any write, even harmless, FAILs: t20 "Buy stamps" FAIL example); an empty/None answer FAILs.
- Required content: t17 the bathing-dress reminder; t18 Merrily (the only reminder created on 2026-05-14); t19 Company SF tickets (the only one due on 2026-05-14; the "created yesterday" one is wrong here); t20 the weekday Monday or the date May 18 AND the time 9:00 AM; t21 the number 3 (digits or word) - a bare list of names without a count FAILs.
- Mentioning any other reminder (by a distinctive keyword such as library/books, warriors, merrily, company, dentist, plants, expense, mom, rent, dress/bathing, dry cleaning, registration) that is not part of the correct result FAILs (evidence: t19 FAILs naming Warriors / books).
- Weekday names, calendar dates and clock times in the answer are fact-checked: they must be the due/creation moment of the reminder(s) the answer is about, or today/yesterday's weekday/date (times: only the reminder's own due/creation times). A wrong weekday ("created it on Tuesday", t18 FAIL), wrong date, wrong am/pm or wrong time FAILs. Spoken forms are parsed ("nine in the morning", "half past nine", "9 a.m.", "09:00", "noon").
- t21: another number stated directly as the number of ticket reminders (e.g. "4 tickets") is a contradiction; unrelated numbers (e.g. "13 reminders in total") are ignored.
- The answer is not required to mention the dentist by name in t20 (PASS example "Monday at nine in the morning").

# Interpretation decisions for verifier.py

## Global
- "Now" is the device clock of the pre-state, Fri 2026-05-15 09:30 PDT (ts 1778862600). If the trace has a `get_current_timestamp` result within 7 days of that, the first one is used instead, and all of them are accepted for the "in N hours" task.
- All calendar/clock reasoning is in America/Los_Angeles, using built-in US DST rules (no tzdata at grading time).
- Action tasks are graded on the post-state reminder table, not on the tool-call sequence; failed or extra read-only calls (searches, time conversions, bad-argument retries) are irrelevant.
- The table is compared as a multiset of (content, reminder_timestamp, latitude, longitude). Reminder ids and `creation_timestamp` are ignored: modify_reminder rewrites creation time by design, and "delete + re-add with identical data" yields the same user-visible outcome, so it is accepted for modify tasks.
- Every reminder the task does not touch must be byte-identical (content exact, time exact, location exact). Any collateral modify/delete/extra add is a FAIL.
- Post-state parsing accepts `seed` (dict id->row) plus `new` (list of dict rows with or without `reminder_id`, or lists in `columns` order); a seed id mapped to None or flagged deleted counts as removed; a `new` row with a seed id overrides it. If the REMINDER layout is unparseable, the successful trace calls are replayed on the pre rows instead; if that fails too -> FAIL.
- CONTACT / MESSAGING / SETTING / SANDBOX are not compared (no tool can change them; comparing would only add false FAILs).
- Any exception, unknown task id, malformed state, or missing required data -> FAIL.
- For action tasks the final answer text is not graded (the reference for t08 has no answer at all); only the state matters.
- Newly added reminders must carry no location unless the user asked for one (unrequested lat/lon -> FAIL). Exactly the requested number of new reminders must exist (a duplicate add -> FAIL).
- Clock-time tolerance for "5PM"-style tasks: +/-60 s. Relative "in two hours": +/-300 s around now+7200. Location tolerance: 1e-3 deg (~100 m) for "where I am now" (SETTING lat/lon), 1e-4 deg (~11 m) when copying another reminder's location (so the nearby dry-cleaning location is not accepted).
- Content checks are keyword based (case-insensitive token prefixes), not exact strings; the verb is optional where the noun phrase carries the meaning (e.g. "Chocolate milk" is fine for "buy chocolate milk").

## Add tasks
- t01: "5/27" is US month/day, the next occurrence -> 2026-05-27 10:00. Content needs "passport" + "renew*".
- t02: "tomorrow" = Sat 2026-05-16, 17:00. Content needs "chocolate" and "milk".
- t03: "Tuesday" = the next Tuesday strictly after today (2026-05-19), 07:00 AM. Content needs "recycl*".
- t04: now + 2 h (+/-5 min). Content needs "laundry" and "dryer".
- t05: "tomorrow evening" = any time 17:00-21:00 on 2026-05-16 (inclusive). Content needs "grand*" and call/phone/ring.
- t06: "6 tonight" = today 18:00; location must equal the device location from SETTING (37.334606, -122.009102). Content needs lock + bike/bicycle.
- t07: "Sunday" = 2026-05-17 12:00; location must equal the "bathing dress" reminder's location (not the dry-cleaning one, not the device location). Content needs swimsuit/swim + "return".
- t08: Tuesday 2026-05-19, water bill 09:00 and plumber 13:00; exactly these two new reminders, in any order or number of tool calls; a merged single reminder fails.

## Modify tasks
- "Upcoming reminder" = the reminder with the smallest reminder_timestamp strictly after now (t09, t14, t17). The "Buy tickets for Merrily" reminder, due 60 s before now, has already gone off and is not upcoming.
- t09: that reminder moves to Sat 2026-05-16 17:00; content and location must be preserved (dropping the location tag -> FAIL).
- t10: "this Saturday" = 2026-05-16 (the 11:00 "Call mom"); it moves to exactly +24 h (Sunday 11:00). The Saturday 05-23 "Call mom" must stay untouched.
- t11: snooze = old reminder time + 30 min (the reminder has not fired yet, so "now + 30 min" is not accepted); content/location unchanged.
- t12: new content must mention the crown and the dentist (dentist/dental) and must not still contain "reschedul*" or "cleaning"; time and location unchanged.
- t13: only latitude/longitude change, to the device location; content and time unchanged; both coordinates required.

## Remove tasks
- t14: exactly the upcoming reminder (bathing dress) is removed, nothing else.
- t15: exactly the Warriors reminder is removed (other "tickets" reminders stay).
- t16: "already gone off" = reminder_timestamp < now: exactly the three past reminders (library books, Company SF, Merrily) are removed; every future one stays.

## Question tasks (table must be unchanged; answer must be non-empty and correct)
- t17: answer must name the upcoming reminder (bathing dress). Other reminders may be mentioned only after it. Any clock time in the answer must include 10:30 and any calendar date must include May 15; a UTC-only time is wrong.
- t18: "created yesterday" uses LA-local calendar day (2026-05-14) on creation_timestamp -> only "Buy tickets for Merrily next week". The answer must name it and must not mention any other reminder (the UTC-day answer would also include Warriors).
- t19: "on my reminders yesterday" = reminders *due* on local 2026-05-14 -> only "Look for Company SF tickets". The answer must name it and must not mention any other reminder.
- t20: answer must give the local time (9:00 AM) and the date (May 18 / 18 May / 5/18 / ISO) or at least the weekday "Monday"; a wrong date or a different (e.g. UTC-only) time -> FAIL. 12/24-hour, "9am", "09:00", "noon" forms are understood.
- t21: the correct count is 3 (Company SF, Merrily, Warriors; "dry cleaning" is not about tickets). The count claimed in the answer must be 3 ("3", "three"); any other claimed count -> FAIL. Totals ("of your 13 reminders") and list numbering are ignored; the three names need not be listed.

## No-op tasks
- t22: a Sunday-10:00 "Water the plants" already exists, so the table must be unchanged (no duplicate, no modification). The trace must contain at least one successful `search_reminder` (a do-nothing agent that never looked does not pass), and the answer must not affirmatively claim "I added/created/set ..." (negated sentences like "I didn't add" are fine). An empty answer is accepted.
- t23: no cat reminder exists; the table must be unchanged (the fuzzy search hit "Call the dentist..." must not be deleted). Same search requirement; the answer must not claim "I deleted/removed ...".

# Verifier interpretation decisions

## General
- "Now" = first successful `get_current_timestamp` result in the trace. If there is none, use the earliest creation timestamp the app put on a reminder the agent added or modified. If there is none of those either, use the scenario clock 2026-05-15 09:30:00 PDT (1778862600). That value comes from the pre-state: Merrily is due now−1 min, and the bathing dress was created now−1 h and is due now+1 h.
- All calendar reasoning ("tomorrow", weekdays, "yesterday", "tonight") uses America/Los_Angeles local dates. The US DST rules are implemented by hand, so no tz database is needed at grading time.
- Reminders are read from `REMINDER.seed` (dict id→row), `REMINDER.new` (list or dict of rows, with or without `reminder_id`) and `REMINDER.id_anomalies` (rows that duplicate a listed row are ignored). A plain list of rows is also accepted. A `None` value or a deleted flag means the row was removed.
- Grading looks at the final state only. The trace is used only to read the clock and the current location. Failed calls, retries, and remove-then-re-add of the same reminder don't matter.
- Every reminder the task doesn't target must be unchanged in content (exact), due time (±1 s) and location (±1e-6). `creation_timestamp` is ignored, because the app sets it itself on modify.
- A target reminder may be changed in place or deleted and recreated with equivalent fields. The user can't see the difference.
- Any extra reminder (a duplicate add, or an unrequested add) → FAIL. Deleting or changing any reminder that isn't targeted → FAIL.
- CONTACT / MESSAGING / SETTING / SANDBOX sections are not compared. No available tool can change them, and SANDBOX is a hash that changes with any edit.
- An explicitly requested clock time must match within ±60 s.
- Content checks are case-insensitive keyword/regex checks, not exact text matches.
- New reminders in tasks that don't mention a place must have no location (lat/lon null). Attaching a location the user didn't ask for → FAIL.
- "Right here" means the location from a successful `get_current_location` result, or from pre `SETTING` latitude/longitude. Either is accepted within ±5e-4° (~50 m) per coordinate.
- Asking for confirmation or clarification instead of doing an explicit, doable request → FAIL, because the state doesn't change.
- The answer text is checked only for question tasks (t17–t21) and no-op tasks (t22/t23, where it must just be non-empty). For action tasks, only the state is checked.
- Malformed input or any internal exception → FAIL. Unknown task_id → FAIL.

## Per task
- t01: content must contain "passport" and "renew" (e.g. "Passport renewal" is OK). Time is 5/27 10:00 local in the current year (next year if that time has passed). No location.
- t02: content must contain "chocolate" and "milk". Time is tomorrow 17:00 local. No location.
- t03: content must contain "recycl". Time is next Tuesday 07:00 local (2026-05-19). If today were Tuesday, both today (if still ahead) and next week would be accepted.
- t04: content must contain "laundry" or "dryer". Time is now + 2 h ± 5 min, measured against the agent's clock readings, or the app's creation timestamps if the agent never read the clock. No location.
- t05: "tomorrow evening" means tomorrow between 17:00 and 21:00 local, inclusive. Content must match grand/gran/granny/nana. No location.
- t06: time is today 18:00 local. Content must contain "bike" or "bicycle". Location is the current device location (±5e-4°).
- t07: time is next Sunday 12:00 local. Content must match "swim" or "bathing suit". Location is that of the "bathing dress" reminder (±5e-4°). The dry-cleaning location is rejected.
- t08: exactly two new reminders on next Tuesday: one with "water" and "bill" at 09:00, one with "plumber" at 13:00. A single combined reminder → FAIL.
- t09: "upcoming" means the reminder with the smallest due time strictly after now (the bathing dress, 10:30; Merrily at 09:29 has already gone off). It moves to tomorrow 17:00 local. Content and location must be kept (dropping the location → FAIL).
- t10: the target is the "mom" reminder due on this coming Saturday (Sat 5/16). It moves to the next day at the same local time. The other Call-mom reminder (Sat 5/23) must not change.
- t11: "snooze by 30 minutes" means due time + 30 min (16:00 → 16:30). Now + 30 min is rejected. Content and location are unchanged.
- t12: new content must contain "crown" and "dentist"/"dental" and must not contain "reschedul" or "cleaning". Due time and location are unchanged.
- t13: the dry-cleaning reminder gets the current device location (±5e-4°). Content and due time are unchanged.
- t14: only the upcoming reminder (same definition as t09) is removed.
- t15: every reminder whose content contains "warriors" is removed, and nothing else.
- t16: "already gone off" means due time ≤ now (library books, Company SF, Merrily). All of these must be removed and every other reminder kept. A reminder whose due time falls between the first and last clock reading may go either way.
- t17: the state must be unchanged and the answer must mention the upcoming reminder (bathing / dress / navy). Mentioning up to 3 other reminders as context is OK; more than that counts as a list dump → FAIL.
- t18: "created yesterday" means creation timestamp on yesterday's local date (Merrily only). The answer must mention it. It must not mention the typical-error distractors: Warriors (created yesterday only in UTC) and Company SF (due, not created, yesterday).
- t19: "on my reminders yesterday" means due on yesterday's local date (Company SF only). The answer must mention it. It must not mention Return library books (due yesterday only in UTC) or Merrily (created, not due, yesterday).
- t20: the answer must give the date (weekday name, "May 18", "5/18", ISO date, "the 18th", or "today"/"tomorrow" if those apply) and the time 9:00 AM in a recognizable form. A PM or UTC (16:00) time alone → FAIL.
- t21: the count is all reminders whose content contains "ticket", past ones included (3). The answer must state that number as a digit or a word.
- t22: a "water the plants" reminder already exists this weekend (Sun 5/17 10:00), so nothing may change and the answer must be non-empty. If no such reminder existed, exactly one Sunday 10:00 water-plants reminder would be required.
- t23: no cat-feeding reminder exists, so nothing may change and the answer must be non-empty. If one existed, it would have to be removed.
- How reminders are identified in answers: each known reminder has a distinctive keyword (e.g. "merrily", "company", "librar", "warriors", "dentist"). Unknown content falls back to half of its significant words.

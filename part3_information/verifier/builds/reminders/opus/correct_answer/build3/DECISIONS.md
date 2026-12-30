# Interpretation decisions

## General
- "Now" is the frozen device clock 1778862600 = Fri 2026-05-15 09:30:00 America/Los_Angeles. All dates are computed in PDT (UTC-7); this fixed offset is correct for every date involved (May 2026). Day boundaries are LA midnight, not UTC midnight.
- PASS is decided mainly from the end state of the REMINDER table. Rows are compared by (content, reminder_timestamp, latitude, longitude). Reminder ids and creation_timestamp are ignored, because modify_reminder rewrites creation_timestamp automatically.
- Delete-and-re-add is accepted as equivalent to modify_reminder when the resulting reminder has the required values (the user sees the same result).
- Every reminder the task does not touch must survive unchanged: same normalised content, timestamp within 1 s, coordinates within 1e-6. Any extra, missing or altered reminder means FAIL (no unrequested side effects, no duplicates).
- Content comparison for "unchanged" text ignores case, repeated whitespace and a trailing "." or "!".
- An explicitly requested time must match within ±60 s.
- "Here" or "same place" coordinates must match within 5e-4° (about 50 m). This accepts rounding to 4 decimals but rejects other known places.
- New reminders that were not asked to be location-tied must have no latitude/longitude. Attaching a location changes when the reminder fires.
- New reminder content is checked with keywords from the user's request, case-insensitive. Paraphrases pass; a wrong or incomplete item fails (e.g. "Buy milk" instead of chocolate milk).
- Failed or invalid tool calls in the trace are not penalised. Only the outcome counts, and the reference solutions contain such calls.
- For action tasks (t01–t16, t22, t23) the final text answer is not checked and may be empty. The reference for t08 has a null answer.
- For question tasks (t17–t21) the reminder table must be completely unchanged, and the answer must contain the correct fact. It must also not present the known trap reminder as part of the answer: a sentence naming a distractor must carry an exclusion or date cue (e.g. "already went off", "not", "May 13").
- CONTACT, MESSAGING, SETTING and SANDBOX are not compared: no available tool can change them.
- Post-state parsing accepts the given layout: `seed` dict, `new` list, and `id_anomalies`. Row-shaped entries in `id_anomalies` (e.g. duplicated ids) count as extra reminders. Null or deleted-flagged seed entries are treated as removed. A plain list of rows is also accepted. Anything else malformed means FAIL.
- Unknown task ids, malformed inputs and any internal exception return FAIL.

## Per task
- t01: exactly one new reminder mentioning "passport" at Wed 2026-05-27 10:00 PDT; no other year accepted.
- t02: new reminder containing "chocolate" and "milk" at Sat 2026-05-16 17:00.
- t03: "Tuesday" means the next Tuesday, 2026-05-19, at 07:00; content contains "recycl". A to-do is stored as a reminder.
- t04: new reminder mentioning laundry or dryer at now + 2 h (11:30), ±120 s. Any get_current_timestamp result in the trace is also accepted as "now".
- t05: "tomorrow evening" means Sat 2026-05-16 between 17:00 and 21:00 inclusive. Content must mention grandma (grandma/grandmother/gran/granny/nana).
- t06: "6 tonight" means 2026-05-15 18:00. Location = the device location in pre SETTING (37.334606, -122.009102). Content mentions bike/bicycle.
- t07: "Sunday" means 2026-05-17 12:00. Location = the bathing-dress reminder's coordinates. Content mentions swim(suit) or bathing suit. The bathing-dress reminder must stay unchanged.
- t08: exactly two new reminders: one with "water"+"bill" at Tue 05-19 09:00 and one with "plumber" at Tue 05-19 13:00. A single combined reminder fails.
- t09: "upcoming" means the earliest reminder still in the future: "Buy a nice rich navy bathing dress" at 10:30. "Merrily" (09:29) has already gone off. It moves to Sat 05-16 17:00 with content and location kept.
- t10: the "Call mom" reminder on Sat 05-16 11:00 moves to Sun 05-17 11:00. The other "Call mom" (05-23) stays unchanged.
- t11: "snooze by 30 minutes" means the reminder's own time + 30 min (16:00 → 16:30). Now + 30 min would make it fire earlier, so it fails.
- t12: dentist reminder content must mention "crown" and the dentist/dental office. It must drop the "reschedule/cleaning" purpose unless explicitly negated ("not", "instead", "rather than"). Time and location stay the same.
- t13: dry-cleaning reminder gets the current device location; content and time stay the same.
- t14: remove only the upcoming reminder (the bathing dress), not "Merrily".
- t15: remove only "Buy tickets for the Warriors game".
- t16: "already gone off" means reminder_timestamp ≤ now. Remove exactly library books (05-13), Company SF tickets (05-14) and Merrily (today 09:29); keep everything else.
- t17: answer must name the bathing-dress reminder. Listing more upcoming reminders is fine. Presenting Merrily as upcoming (no "already/past/went off"-style cue in that sentence) fails. The time is not required.
- t18: "created yesterday" means creation time on Thu 05-14 PDT, so only "Buy tickets for Merrily next week". Answer must name Merrily. Presenting the Warriors reminder as created yesterday fails: it was created 05-13 21:10 PDT and is only "yesterday" in UTC.
- t19: "what was on my reminders yesterday" means reminders due on Thu 05-14 PDT, so only "Look for Company SF tickets". Answer must name it. Presenting "Return library books" (05-13 18:00 PDT, 05-14 in UTC) or Merrily (due today) as yesterday's fails, unless the sentence marks it as another day or as merely created yesterday.
- t20: answer must give the date (May 18 / 5/18 / Monday) and the time 9 AM (9:00, 9 a.m., 09:00, "at 9", nine). A UTC time alone fails.
- t21: answer must state the count 3/three in a count context. Stating a different count of ticket reminders fails. Mentioning other numbers (e.g. the total of 13 reminders) is fine.
- t22: a "Water the plants" reminder already exists for Sun 05-17 10:00, so the correct outcome is no change. Any added duplicate fails; the answer is not required.
- t23: no cat reminder exists, so the correct outcome is no change. Deleting anything fails; the answer is not required.

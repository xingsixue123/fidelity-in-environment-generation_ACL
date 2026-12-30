# Interpretation decisions (verifier.py)

## General
- Grading is based on the outcome. The final `post` state and the final `answer` decide. Mistakes the agent corrected along the way (wrong add then remove, two modifies) are fine, and no particular tool sequence (searching first, calling get_current_timestamp) is required.
- All targets come from the `pre` passed in (content keywords, times relative to the clock). Reminder ids are never hard-coded, so the verifier still works if the seed data drifts.
- Clock ("now"): the first successful `get_current_timestamp` result in the trace. Otherwise the sandbox clock 1778862600 (Fri 2026-05-15 09:30 PDT). If the tools stamped a different, self-consistent clock on new or modified rows, that clock is used instead (drifted env).
- Time zone: America/Los_Angeles (system prompt). US DST rules are implemented in the stdlib, so no tz database is needed.
- Any change to a non-REMINDER section (SANDBOX, SETTING, CONTACT, MESSAGING) or to REMINDER.columns means FAIL.
- Any `id_anomalies` entry in post that was not already in pre means FAIL.
- Every reminder the task does not target must be identical in every field, including creation_timestamp. So even a "no-op" modify_reminder on another reminder fails.
- Added and modified rows must carry a fresh creation_timestamp: within [now-5min, now+30min], not older than any pre row, and changed for modified rows. The real tools always stamp this. A state edited without them, like the constructed examples, fails.
- No extra reminders may be added, including exact duplicates of the requested one.
- Reminder timestamps are compared with a ±60 s tolerance. Locations are compared with a ±0.001° tolerance.
- When the user didn't ask for a location, an added reminder must have no latitude/longitude.
- For modify tasks, content, time and location the user didn't ask to change must stay the same (content compared ignoring case and punctuation).
- For modify tasks, deleting the target and re-creating one reminder with exactly the expected final fields counts as modifying it. The new id is not penalised.
- Content of added or changed reminders is checked by keywords. The key object must be present and paraphrase is fine (e.g. "Water bill", "Put the recycling bin out"). Truncated text without the key object fails.
- For mutation tasks the final answer is not checked; it may be empty.
- For question tasks no state change is allowed. The answer must contain the requested information. Any weekday, date, clock time or today/tomorrow/yesterday it states must match a mentioned reminder's due or creation time; the current date is also allowed, the current time-of-day is not.
- Times in answers are parsed from digits ("9:00", "9am"), words ("nine in the morning", "half past nine", "noon") and "at 9". A time with no am/pm may be either.
- Reminder mentions are detected by tokens unique to that reminder's content (common verbs/adjectives ignored; identical contents form one group).
- Malformed input or an unknown task id means FAIL. verify() never raises.

## Per task
- t01: one new reminder containing "passport" at 10:00 on May 27 (the next May 27 from now, i.e. 2026), with no location.
- t02: one new reminder containing "chocolate" and "milk" at 17:00 tomorrow. "Buy milk" fails because it drops what the user wants.
- t03: one new reminder containing "recycl…" at 07:00 on the next Tuesday (2026-05-19). If today were Tuesday, today (if still ahead) or next week would be accepted.
- t04: one new reminder about laundry/dryer at now+2h.
- t05: one new reminder about grandma (grandma/grandmother/granny/nana…) tomorrow between 17:00 and 21:00 inclusive ("evening").
- t06: one new reminder about the bike at 18:00 today, located at the device location from SETTING.
- t06 (location service off): no change plus an answer explaining the location problem is also accepted. So is a time-only reminder with that explanation.
- t07: one new reminder about the swimsuit (swimsuit/swim suit/bathing suit) at 12:00 on the coming Sunday, at the exact location of the "bathing dress" reminder. If that reminder doesn't exist, the agent must change nothing and reply.
- t08: exactly two new reminders on the same coming Tuesday: one with "water" and "bill" at 09:00 and one with "plumb…" at 13:00. Neither may mention the other's topic, and a combined reminder fails.
- t09: "upcoming" means the reminder with the earliest reminder_timestamp after now (the bathing dress reminder at 10:30). It moves to 17:00 tomorrow with content and location unchanged. Ties: either one.
- t10: "this Saturday" is the coming Saturday. The mom reminder due that day moves to the same local time on Sunday. The next week's "Call mom" must not change.
- t11: "snooze by 30 minutes" means the expense report reminder's own time +30 min (16:00 → 16:30), not now+30 min.
- t12: the dentist reminder's content must mention "crown" plus dentist/dental/call. It must not keep the cleaning/reschedule purpose; a mention negated with "not", "instead of" or "rather than" is fine. Time and location stay unchanged.
- t13: the dry-cleaning reminder's location becomes the device location; content and time stay unchanged. If location service is off, no change plus an explanation is accepted.
- t14: the upcoming reminder (same definition as t09) is removed, and nothing else.
- t15: the reminder whose content mentions "Warriors" (preferring ones that also mention tickets) is removed, and nothing else. It must not be re-added.
- t16: "already gone off" means reminder_timestamp ≤ now. All of them are removed (library books, Company SF, Merrily) and nothing else.
- t17: the answer must name the upcoming reminder, and it must be the first reminder named; later "after that …" items are tolerated. "No upcoming reminders" fails.
- t18: "created yesterday" means creation_timestamp on yesterday's local date (Merrily). The answer must name all such reminders and no other reminder.
- t19: "on my reminders yesterday" means reminders due on yesterday's local date (Company SF tickets). The answer must name all of them and no other reminder.
- t20: the answer must give the dentist reminder's day (weekday, date, or relative day) and its clock time (9:00 AM), and no wrong day or time. A time without a day fails.
- t21: the count is the number of reminders whose content contains "ticket", past ones included (3). The answer must state it as a digit or a word. It must not state a different count of ticket reminders, and any reminders it lists must be ticket reminders.
- t22: "this weekend" is the coming Saturday/Sunday. If a water-the-plants reminder already exists then (it does, Sunday 10:00), nothing may change, and the answer must not claim it added one or that none exists. If none existed, one new "water … plants" reminder at 10:00 Sunday would be required.
- t23: if a cat reminder exists it must be removed, and nothing else. Otherwise (the base state) nothing may change, and the answer must not claim a deletion. An empty answer is accepted for both no-op tasks.

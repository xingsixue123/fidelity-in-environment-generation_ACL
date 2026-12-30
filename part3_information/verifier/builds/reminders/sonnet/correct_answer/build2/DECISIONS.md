# Interpretation decisions for `verifier.py`

## Frame of reference
- Device clock is fixed at `NOW = 1778862600` (Fri 2026-05-15 09:30:00 America/Los_Angeles, PDT = UTC-7). All "today / tomorrow / yesterday / Sunday / Tuesday" are computed from it, in the user's time zone (the system prompt says America/Los_Angeles). The tool results in the reference solutions and the seed data (a reminder due 60 s before NOW) confirm this clock.
- The LA UTC offset is computed from the US DST rules inside the verifier (no tz database / file access at grading time).
- "Tuesday", "Sunday" = the next such weekday strictly after today (Tue 2026-05-19, Sun 2026-05-17). "5/27" = May 27 of the current year (US month/day order), 2026.
- Because the weekday words are the *next* occurrence, an episode that picks any other Tuesday/Sunday FAILs.

## Grading source
- Action tasks are judged on the **final reminder table in `post`** (`REMINDER.seed` dict + `REMINDER.new` rows, rows as dicts or as lists in `REMINDER.columns` order; `None`/deleted seed entries count as removed). The `ok` flags and the order of tool calls do not matter: failed or exploratory calls are ignored, and net-zero churn that ends in the right state is fine.
- If the post `REMINDER` table cannot be parsed at all, the table is rebuilt by replaying the successful (`ok: true`) add/modify/remove calls of the trace; if that is impossible too -> FAIL.
- `id_anomalies` and `SANDBOX` (row count / hash) are ignored. `creation_timestamp` is ignored everywhere (modify_reminder rewrites it automatically).
- `CONTACT`, `MESSAGING`, `SETTING` must be unchanged (order-insensitive compare); a difference -> FAIL. Missing sections in `post` are not penalised.
- Unknown task id, unparsable pre/post, any exception -> FAIL.

## Side effects (all tasks)
- Every reminder that is not the target of the task must still exist **with the same id** and the same content / time / location. Deleting-and-recreating, editing, or moving a bystander -> FAIL.
- No extra reminders: the set of new/changed rows must be exactly what the task asks for (a duplicate add, an extra "helpful" reminder, or a leftover wrong reminder -> FAIL). A wrong reminder that the agent itself removed or corrected again does not count (final state only).
- Content is judged by required keywords (case-insensitive), not exact wording: the key noun(s) must be there, the verb is not required ("Chocolate milk", "Passport renewal" are fine). Extra words are fine.
- An added reminder must carry **no** location unless the user asked for one (attaching "here" to a passport reminder -> FAIL).
- Modifying tasks may be done with `modify_reminder`, or with remove + re-add of an identical-except-requested reminder (same content and location, new id) – accepted, because the visible result is the same. The unchanged parts (content, location, and the time when only content/location is asked) must be preserved.

## Time tolerances
- Explicit date + clock time (t01-t03, t06-t11): ±60 s.
- "In two hours" (t04): ±5 min around NOW+7200 (also around the first `get_current_timestamp` result in the trace, if the clock was not frozen).
- "Tomorrow evening" (t05): any time tomorrow (Sat 5/16) from 17:00 to 21:00 inclusive; the exact hour is the agent's choice.
- Location copied from the device / another reminder: both lat and lon within 5e-4 degrees (~55 m) so rounded coordinates are accepted; the other known places (dry cleaning, bathing dress, device) are > 7e-4 / 7e-3 apart so they cannot be confused.

## Per-task readings
- t01 passport: one new reminder, content has "passport", 2026-05-27 10:00, no location.
- t02 milk: "chocolate" + "milk", 2026-05-16 17:00.
- t03 recycling: content has "recycl", Tue 2026-05-19 07:00 (a "to-do" is just a reminder here).
- t04 laundry: content has "laundry" (dryer optional), now+2 h.
- t05 grandma: grandma/grandmother/granny/gran/nana, tomorrow 17:00-21:00.
- t06 bike: "bike"/"bicycle", today 18:00 (6 pm "tonight"), location = device location (SETTING / `get_current_location`).
- t07 swimsuit: "swimsuit"/"swim suit"/"swimwear", Sun 2026-05-17 12:00, location = the "bathing dress" reminder's location (not the device location, not dry cleaning). The bathing-dress reminder itself must stay untouched.
- t08: exactly two new reminders: "water bill" Tue 09:00 and "plumber" Tue 13:00 (either order; a single combined reminder -> FAIL).
- t09 "upcoming": the next reminder with `reminder_timestamp >= NOW` (the bathing-dress reminder at 10:30; the Merrily reminder 60 s in the past has already gone off). It must move to tomorrow 17:00 keeping content and location.
- t10: only the Saturday (5/16 11:00) "Call mom" moves to Sun 5/17 11:00; the 5/23 "Call mom" stays; content unchanged.
- t11 snooze: new time = old time + 30 min (not now + 30 min); everything else unchanged.
- t12 dentist: new content must mention "crown" and "dentist"/"dental" and must not keep "reschedule" or "cleaning"; time and location unchanged.
- t13 dry cleaning: lat+lon both set to the device location (both required); content and time unchanged.
- t14: exactly the upcoming reminder (same definition as t09) is removed, nothing else.
- t15: exactly the Warriors tickets reminder is removed (not the other ticket reminders).
- t16 "already gone off": all reminders with time <= NOW (library books, Company SF tickets, Merrily at NOW-60 s) – all three must go, nothing else.
- t17/t18/t19/t20/t21: read-only; any change to any reminder (even a harmless-looking edit) -> FAIL, and an empty/None answer -> FAIL.
- t22: "Water the plants" already exists on Sun 5/17 10:00 (this weekend) -> nothing may change (no add, no edit). t23: no cat reminder exists -> nothing may change (no delete of a fuzzy match, no add). For t22/t23 the agent must have made at least one successful `search_reminder` (it cannot know otherwise). The final text may be empty, but must not claim (without negation, "I've added/created/set…" resp. "I've deleted/removed…") an action that did not happen.

## Answer checking (question tasks)
- Text is lower-cased, markdown/curly quotes stripped. A reminder is "mentioned" through a key phrase of its content (e.g. "bathing dress", "merrily", "company sf", "warriors").
- t17 "upcoming": the bathing-dress reminder must be mentioned and be the first reminder mentioned (listing later ones afterwards is allowed). Time is not checked (the answer may quote the current time).
- t18 "created yesterday" (creation time in yesterday's local day = Merrily only) and t19 "on my reminders yesterday" (reminder time in yesterday's local day = Company SF only; read as *due* yesterday, not created): the target must be mentioned and no other reminder may be mentioned unless that sentence/line is negated or contrasted ("not", "isn't", "already", "instead", "no", …).
- t20: answer must give the right date (Monday / May 18 / 5/18 / 2026-05-18) and the right local time 9:00 AM (9 am, 9:00, 09:00). UTC-only times (16:00) or 9 PM -> FAIL.
- t21: the count is 3 (reminders whose content contains "ticket"; the fuzzy-match dry-cleaning result is not one). The answer must state 3 / "three"; any other stated count -> FAIL. List numbering, times, dates, "out of N total", "N of them" are not read as count claims. Mentioning the dry-cleaning reminder as a non-match is fine.
- No check of the final text on pure action tasks (t01-t16): the state decides; `answer` may be None.

# DECISIONS — reading choices behind verifier.py

## General
- Verdicts are outcome based: the REMINDER table of `post` is diffed against `pre` (by reminder id); the diff must be exactly what the task asks for. CONTACT / MESSAGING / SETTING / SANDBOX are ignored (no tool can change them).
- State reader accepts `{seed, new, columns}` with `new` as list of dicts, list of column-ordered lists, dict id->fields or column-oriented dict; a seed row that is missing from `seed` (or listed in a `deleted`/`removed` list) counts as removed; modified seed rows are read in place. `id_anomalies` is ignored.
- Every reminder that is not a target of the task must be identical afterwards, including `creation_timestamp`; any extra, missing or touched reminder -> FAIL.
- Extra/duplicate new reminders -> FAIL (an exact duplicate would fire twice); adding then deleting a scratch reminder is fine because only the final state counts.
- A new reminder gets no location unless the task asks for one (an unrequested lat/long -> FAIL); a modification must preserve the existing location and content unless the task asks to change them.
- A modification is accepted either in place (modify_reminder) or as delete + one new reminder with the same fields except the changed ones (user-visible result is the same; creation_timestamp is refreshed by modify anyway).
- Failed/erroring tool calls, extra read-only calls and the order of calls are not penalised; only the final state (and, for question tasks, the answer) counts. Action tasks: the answer text is not checked.
- Time zone is America/Los_Angeles (as in the system prompt and the example trace: 5/27 10:00 -> 1779901200). DST is implemented by hand (US rules), no tz database needed.
- "Now" is not in the state. Order of evidence: `get_current_timestamp` results in the trace (min/max/first, plus creation_timestamps of rows the agent added or modified if within 6 h); if the trace has no clock call, creation_timestamps of added/changed rows (they are stamped with the device clock); if there is no evidence at all, two probe instants 2026-05-15 09:28:58 and 09:30:00 PDT (derived from the seed data: latest event 09:28:58, "yesterday" tasks only fit 5/15). A task passes if it passes for any one candidate "now" (so with no clock evidence both readings of the 09:29:00 "Merrily" reminder - still upcoming / already gone off - are accepted).
- Clock times given by the user (10am, 5PM, noon...) must match to within 60 s; "in two hours" within 5 min of now+2h; coordinates: "right here" within 1e-3 deg of the device location (SETTING in pre/post or get_current_location in the trace), "same place as reminder X" within 1e-4 deg of X's coordinates.
- Content checks are keyword based and case-insensitive (e.g. passport+renew), tolerant to wording ("Renew passport", "Take out recycling"), but the key nouns/verb must be there.
- Weekday names resolve to the next such weekday strictly after "now" (Friday 5/15 -> Tuesday 5/19, Sunday 5/17).
- Unknown task id, malformed pre/post/trace, missing REMINDER table, any exception -> FAIL.

## Per task
- t01: exactly one new reminder, content has "passport" and "renew", time 5/27 10:00 PDT (year = next occurrence, 2026), no location.
- t02: one new reminder "chocolate" + "milk", tomorrow (local date + 1) 17:00, no location.
- t03: one new reminder with "recycl" + take/put/bring/out, next Tuesday 07:00 (5/19), no location.
- t04: one new reminder "laundry" + "dryer" at now + 2 h (+-5 min), no location.
- t05: "tomorrow evening" has no exact time: any time from 17:00 to 21:00 tomorrow is accepted; content "grandma"(or grandmother/granny) + call; no location.
- t06: reminder "bike" + "lock" today 18:00 with latitude/longitude equal to the device location (+-1e-3); missing location -> FAIL.
- t07: reminder "swimsuit" + "return" next Sunday (5/17) 12:00 with the coordinates of the "bathing dress" reminder (not the current location, not the dry-cleaning one); the bathing-dress reminder itself must stay unchanged.
- t08: exactly two new reminders: water+bill at Tuesday 5/19 09:00 and plumber at 13:00 (either creation order, one reminder each, no merged or swapped times).
- t09: "upcoming" = earliest reminder with reminder_timestamp > now (10:30 bathing dress when now is 09:30). It must move to tomorrow 17:00 with content and location untouched. Pushing a different reminder, or clearing the location -> FAIL.
- t10: "this Saturday" = first Saturday on/after today (5/16): that "Call mom" moves to Sunday 5/17 at the same local clock time (11:00); the other "Call mom" (5/23) must stay.
- t11: "snooze by 30 minutes" = reminder time + 30 min (16:00 -> 16:30), not now + 30 min, while the reminder has not fired yet (if it already fired, now + 30 min is also accepted).
- t12: dentist reminder content must mention dentist + crown + a call/phone verb and must no longer say reschedule/cleaning; time and location unchanged.
- t13: dry-cleaning reminder gets the device coordinates (+-1e-3); content and time unchanged; clearing or other coordinates -> FAIL.
- t14: remove exactly the upcoming reminder (same definition as t09) and nothing else.
- t15: remove exactly the "Warriors tickets" reminder (not the other ticket reminders).
- t16: "already gone off" = reminder_timestamp < now; exactly those are removed (with now = 09:30 that includes the 09:29 Merrily one), none of the later ones.
- t17: answer must name the upcoming reminder (bathing dress); state must be unchanged. Another reminder may be mentioned only if it is explicitly marked as already past, or (at most one) after the right one; listing everything -> FAIL.
- t18: "created yesterday" = creation_timestamp on yesterday's local date (Merrily reminder); the answer must name it and no other reminder; state unchanged.
- t19: "on my reminders yesterday" = reminders due yesterday (Company SF tickets, 5/14 09:30), not those created yesterday; answer must name it and no other reminder; state unchanged.
- t20: answer must give the dentist reminder's date (Monday / May 18 / 5/18 / ISO; a contradicting explicit date -> FAIL) and local time 9:00 AM (any common format; UTC-only time -> FAIL); state unchanged.
- t21: count of reminders whose content contains "ticket" = 3; the answer's count claim must be 3 (digit or word; list numbering, dates and times are ignored; totals >= 13 are ignored; any other small number -> FAIL); state unchanged.
- t22: a "Water the plants" reminder already exists on Sunday 10:00 -> state must be completely unchanged, the trace must contain a successful search_reminder (the agent actually looked), the answer must be non-empty, must not claim to have added something, and must refer to the existing reminder.
- t23: no cat reminder exists -> state completely unchanged, a successful search_reminder in the trace, a non-empty answer that says nothing was found (negation) and does not claim a deletion.

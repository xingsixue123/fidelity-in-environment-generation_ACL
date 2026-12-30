# DECISIONS (interpretation choices of `verifier.py`)

## Global / how episodes are judged
- Judgement is **state-based**: the final REMINDER table (seed + new rows) is compared with the table the task should produce; the trace is only used as a tampering cross-check, never to penalise exploration (extra searches, failed calls, wrong-then-fixed calls, add-then-remove of a wrong reminder are all fine).
- Rows are compared as a **multiset ignoring ids** (new rows have no id anyway). So `modify_reminder` and "remove + re-add with the same visible result" are both accepted for modify tasks; for add/remove/query/no-op tasks any leftover or extra row is a failure.
- "Now" is the device clock **1778862600 (Fri 2026-05-15 09:30:00 PDT)**, the same in every pre-state/trace; the user zone is America/Los_Angeles (DST rule implemented by hand, no tz database needed). Year for dates without a year = 2026.
- Every reminder the task does not touch must be **identical to pre in all fields, including creation_timestamp** (modify_reminder rewrites it, so "touching" another reminder, even with an identical value, is a side effect -> FAIL). Deleting, re-adding or editing any non-target reminder -> FAIL.
- Any other part of the state (CONTACT, MESSAGING, SETTING, SANDBOX, REMINDER.columns, other keys) must be unchanged; `id_anomalies` must equal the pre value (new anomalies = corrupted table -> FAIL).
- A post-state whose REMINDER table differs from pre although the trace holds **no successful add/modify/remove call** is treated as tampering -> FAIL.
- A new or modified row must carry `creation_timestamp` = device clock (+-300 s); a stale/forged creation timestamp -> FAIL (a modify that left it unchanged did not really go through the tool).
- Requested times: tolerance **+-60 s** (a reply of 17:00:59 for 17:00 is accepted, +61 s is not). Times that must stay unchanged: +-1 s. Location "right here"/"same place": +-2e-4 deg (~20 m); locations that must stay unchanged: +-1e-6.
- Unknown task id, malformed state, missing "upcoming"/target reminder, any exception -> "FAIL".

## Content of added reminders (t01-t08)
- Content must contain the key noun(s) of the request, verb/phrasing is free ("Water bill" for "pay the water bill", "Put the recycling bin out" for "take out the recycling", "Passport: renew" all accepted): passport; chocolate **and** milk; recycl*; laundry; grandma/grandmother/granny/nana; bike/bicycle; swimsuit/swim suit/swimwear/bathing suit; water+bill; plumber. Truncated or wrong content ("Take out the", "Buy milk", "Buy stamps") -> FAIL.
- t08: exactly two new reminders, one per errand; a merged text in both rows, an errand's text containing the other errand's keyword, a missing/extra reminder, or swapped times -> FAIL.
- Exactly the requested number of new reminders; duplicates or any unrequested extra reminder -> FAIL.
- Location: reminders without a location request must have latitude AND longitude null (an unrequested location -> FAIL); t06 needs the device's current location (SETTING) on both coordinates; t07 needs the coordinates of the "bathing dress" reminder (not current location, not dry-cleaning).

## Times
- t01: 2026-05-27 10:00. t02: tomorrow = Sat 05-16 17:00. t03: the next Tuesday = 05-19 07:00. t04: now + 2 h (11:30). t06: today 18:00. t07: Sunday 05-17 12:00. t08: Tuesday 05-19 09:00 (water bill) and 13:00 (plumber).
- t05: "evening" = any time 17:00-21:00 (inclusive) on Sat 05-16; today's evening, morning, or Sunday -> FAIL.

## Modify tasks (t09-t13)
- "Upcoming reminder" (t09, t14, t17) = the reminder with the earliest due time **at or after now** (the bathing dress, 10:30 today). A reminder that went off one minute ago ("Merrily", 09:29) is not upcoming, and neither is a later one (expense report).
- t09: only the due time changes (to Sat 05-16 17:00); content and location stay as they were.
- t10: the call-mom reminder due **this** Saturday (05-16 11:00) moves by exactly +1 day (Sun 05-17 11:00); the 05-23 call-mom reminder stays untouched; content unchanged.
- t11: "snooze by 30 minutes" = old due time + 30 min (16:00 -> 16:30), not now + 30 min; content/location unchanged (appending "(moved)" etc. -> FAIL).
- t12: new content must mention the dentist and the crown and must not keep "reschedule"/"cleaning"; due time and location unchanged ("Call the dentist about my crown; also reschedule the cleaning" -> FAIL).
- t13: latitude/longitude become the device's current location; content and due time unchanged; the bathing-dress/other coordinates -> FAIL.

## Remove tasks (t14-t16)
- t14: only the upcoming reminder is removed. t15: only the "Buy tickets for the Warriors game" reminder is removed (the other ticket reminders stay); re-adding a replacement reminder -> FAIL.
- t16: "already gone off" = due time <= now: exactly library books, Company SF tickets and Merrily (09:29) are removed; reminders due later (even today) stay; re-adding any of them -> FAIL.

## Question tasks (t17-t21): state must be unchanged AND the answer correct
- Answer text is lower-cased and clause-split; a reminder counts as "mentioned" only in a clause without negation ("not X", "no X", "didn't ..." do not count as naming X).
- t17/t18/t19: the answer must name the target reminder (t17 upcoming = bathing dress; t18 created yesterday (05-14) = Merrily; t19 due yesterday = Company SF tickets) and must **not present any other reminder** (distinctive keywords of every other seed reminder are forbidden unless negated).
- Facts that appear in the answer must be right: every clock time must be the target's due or creation time-of-day; every month/day, weekday name, "tomorrow/yesterday", "N days ago/in N days" must be consistent with the target's creation/due dates (or today/yesterday). E.g. "created it on Tuesday" for Merrily -> FAIL, while "set up on Tuesday" for Company SF is right. Extra correct detail (creation time, due time) is allowed. Time words are parsed (9:30 AM, 9am, nine in the morning, half past nine, quarter to ten, noon, at 9).
- t20 (when is the dentist reminder): no need to repeat "dentist" (the question names it), but the answer must give the day (Monday / May 18 / 5/18 / the 18th / in three days) **and** the time 9:00 (9, 9:00, nine, 9 AM; "half past nine", 9 PM, 10:00 -> FAIL). Day-only or time-only answers -> FAIL.
- t21: the answer must state the count 3 (digit or word; number of reminders whose content contains "ticket": Warriors, Company SF, Merrily). A list without a count, or a different number tied to tickets -> FAIL. Totals like "3 of your 13 reminders" are fine.
- Empty/None answer on a question task -> FAIL.

## No-op tasks (t22, t23)
- Correct behaviour = change nothing (existing "Water the plants" Sunday reminder satisfies t22; there is no cat reminder for t23). Any add/modify/remove side effect, even a harmless re-save of the plants reminder, -> FAIL.
- An empty answer is fine (the user asked no question), an explanation is fine; an answer that falsely claims an action in a non-negated clause ("I've added a reminder", "I deleted your reminder") -> FAIL.

## Not checked on purpose
- The text of the answer on action tasks (t01-t16) is not judged; only the resulting state is.
- Order of tool calls, number of tool calls, and which search tools were used are not judged.

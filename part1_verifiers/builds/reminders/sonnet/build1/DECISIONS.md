# DECISIONS (interpretation choices made by the verifier)

## General
- Outcome based: PASS is decided from the final reminder table (`post["REMINDER"]`) plus, for question tasks, the answer text; the trace is used only for the device clock, the device location, "did the agent look" and "did it mutate anything".
- Reminder table is read from `REMINDER.seed` (id -> row; removed rows are simply absent) plus `REMINDER.new` (list of dict rows with `reminder_id`, or list rows in `columns` order); other plausible layouts (flat list, id->row dict, `deleted` flag) are tolerated. If the post table cannot be parsed at all, the final table is rebuilt by replaying the successful mutating calls of the trace; if the *pre* table cannot be parsed the verdict is FAIL.
- Only the REMINDER table is judged; CONTACT / MESSAGING / SETTING / SANDBOX are ignored (no tool can change them, and SANDBOX holds a hash that legitimately changes).
- "Now" = first successful `get_current_timestamp` result in the trace (the device clock the agent saw); if the agent never read the clock, the smallest creation_timestamp stamped on an added/modified row (within 7 days of the default), else the designed default 2026-05-15 09:30 PDT (inferred from the seed: Merrily reminder due 09:29, bathing-dress reminder due 10:30, exactly one reminder created and one due "yesterday").
- Every relative expression (today, tomorrow, yesterday, Tuesday, Sunday, "this Saturday", upcoming, gone off) is evaluated against that clock in the user's zone America/Los_Angeles (own DST rules, no tz database needed); a UTC-computed timestamp is therefore wrong.
- Weekday names ("Tuesday", "Sunday") mean the next such day strictly after now (this week's Friday -> Tue 19 May, Sun 17 May); "5/27" means the next 27 May (2026).
- Explicit clock times ("10am", "5PM", "noon") must match to within +-60 s; relative times ("in two hours") within +-5 min of clock-reading(s) (or of the new row's creation_timestamp) plus the offset; "evening" accepts 17:00-21:00 local on the right day.
- Coordinates: "right here" / "same place as X" accept a difference of <= 0.001 deg (about 100 m, allows 3-decimal rounding) on both lat and lon; a missing lat or lon is wrong. "Here" = device location from `SETTING` or from a successful `get_current_location` result.
- Reminders the task does not touch must be left exactly as they were: same id and identical content, time, location and creation_timestamp. Removing/re-adding or editing any other reminder is a FAIL.
- Exactly the requested number of reminders must be created: a duplicate, a missing or an extra new reminder is a FAIL; a mistaken reminder that the agent itself removed again before finishing is fine (final state counts).
- New reminders get a location only when the user asked for one (t06, t07); for all other add tasks any latitude/longitude is a FAIL (unrequested side effect).
- Content checks are keyword based and case-insensitive (paraphrases like "Pay water bill", "Lock the bike" pass); the object of the reminder is always required, plus the verb where a different verb would change the meaning (renew passport, lock bike, return swimsuit, call dentist). Extra words, dates or times inside the content are allowed.
- Modifying a reminder: editing in place, or removing it and re-adding an equivalent one (same content/location, new fields), are both accepted; creation_timestamp may change (the tool says it is updated automatically). Fields the user did not ask to change (content, time, location) must be kept; content is compared after lower-casing, whitespace collapsing and stripping trailing punctuation.
- For action tasks the final answer text is not graded (the user asked no question); only the state counts. A missing/empty answer does not fail an action task.
- Failed tool calls (`ok` false) are harmless; unknown / malformed task ids, malformed states or any exception give FAIL.

## Per task
- t01: one new reminder, content has "passport" and "renew", at 2026-05-27 10:00 PDT, no location.
- t02: "tomorrow" = clock date + 1 (Sat 16 May), 17:00 local, content has "chocolate" and "milk".
- t03: next Tuesday (19 May) 07:00 local, content has "recycl".
- t04: now + 7200 s (+-5 min), content has laundry/clothes and dryer/drier; no location.
- t05: tomorrow (16 May) between 17:00 and 21:00 local, content mentions grandma/grandmother/gran/granny/nana.
- t06: today 18:00 local ("6 tonight" = 6 PM today), content has bike and lock, location = device location.
- t07: next Sunday (17 May) 12:00 local, content has swimsuit (or bathing suit/swimwear) and return, location = that of the "bathing dress" reminder (not the dry-cleaning one, not the device location).
- t08: exactly two new reminders on Tue 19 May: water bill 09:00 and plumber 13:00 (matched one to one, any creation order), no location.
- t09: "upcoming" = the pending reminder with the smallest due time after now (bathing dress, Fri 10:30); moved in place to tomorrow (16 May) 17:00; content and location kept; nothing else changes.
- t10: "this Saturday" = the coming Saturday (16 May); the Call-mom reminder due that day is moved to Sunday 17 May at the same local time; the other Call-mom (23 May) must stay untouched.
- t11: "snooze by 30 min" = delay the reminder's own due time by 30 min (16:00 -> 16:30); if it had already fired, now+30 min is accepted too; now+30 min for a not-yet-due reminder (moves it earlier) is wrong.
- t12: dentist reminder content must mention dentist, crown and a call verb, and must no longer mention "cleaning" or "reschedule"; time and location unchanged.
- t13: dry-cleaning reminder gets lat AND lon of the device location; content and time unchanged.
- t14: exactly the upcoming reminder (same definition as t09) is removed, nothing else.
- t15: exactly the "Buy tickets for the Warriors game" reminder is removed (not the Company SF / Merrily ticket reminders).
- t16: every reminder whose due time is <= now (library books, Company SF tickets, Merrily) is removed; every other reminder stays (bathing dress due in an hour, etc.).
- t17-t21 (questions): the reminder table must be unchanged and the agent must not have made any successful add/modify/remove call; an empty or missing answer fails.
- t17: answer must name the upcoming reminder (bathing dress); if it states clock times, 10:30 must be among them.
- t18: "created yesterday" uses the local date of creation_timestamp (Thu 14 May -> Merrily; the Warriors reminder was created Wed 21:10 PDT = Thu in UTC and must not count).
- t19: "what was on my reminders yesterday" = reminders *due* yesterday (Company SF tickets), not the ones created yesterday.
- t17-t19 answer rule: it must name the target reminder(s); the first seeded reminder named in the text must be a target; naming more than 2 other reminders (dumping the list) fails; reminders are recognised by distinctive keywords (e.g. "merrily", "warriors", "bathing", "company", "dentist").
- t20: the answer must give the due time 9:00 AM (any of 9am / 9:00 AM / 09:00 / 9 in the morning appears) and the date Monday 18 May (weekday name, "May 18", "5/18", ISO date or "in 3 days"); the first weekday and the first month-day mentioned must be the right ones, and no other year than 2026 may appear. Other times (e.g. when it was created) may also be mentioned.
- t21: the count is the number of reminders whose content contains "ticket" (3); the answer must state 3 / three; if it makes "N reminders" claims they must all be 3 (the total of 13 is ignored); otherwise the first bare number must be 3. A list without a stated number fails.
- t22 (plants reminder already exists on Sun 10:00): must be a no-op: table unchanged, no successful mutating call, at least one successful `search_reminder` (the agent must actually have looked), and an answer that does not claim to have added/created/set a reminder (unless negated, e.g. "already", "didn't add").
- t23 (no neighbor's-cat reminder): same no-op rule; the answer must not claim to have deleted/removed anything.

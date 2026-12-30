# Verifier interpretation decisions

## Global
- "Now" = first successful `get_current_timestamp` result in the trace; if the agent never read the clock, it is inferred from the seed data ("Merrily" reminder created now−1 day, due now−1 min), i.e. Fri 2026-05-15 09:30:00 PDT (1778862600). Fallback is that constant.
- All calendar words (today/tomorrow/Tuesday/this Saturday/yesterday/evening) are resolved in America/Los_Angeles (system prompt); DST uses built-in US rules (no tz database access).
- Weekday names ("Tuesday", "Sunday", "this Saturday") mean the next date with that weekday on or after today (today only if that time is still in the future). From Fri 05-15: Tue = 05-19, Sat = 05-16, Sun = 05-17.
- Grading is outcome-based on the final REMINDER table: the post table must equal (as a multiset) the expected table derived from the pre table. Every untouched reminder must survive with identical content, reminder time and location; no extra or missing rows.
- Reminder ids and creation timestamps are ignored, so modify-in-place and remove+re-add are both accepted for modify tasks; deleting and re-adding an unrelated reminder identically is harmless and accepted.
- Intermediate mistakes are fine as long as the final state is correct (e.g. a wrong add that is later removed). Duplicate adds fail.
- Failed tool calls and the trace content are not graded. The trace is used only to read the clock and the current location.
- Other databases (contacts, messages, settings) are not graded; no tool can change them.
- Action tasks (t01–t16, t22, t23) are graded on state only; the reply text is not checked. Question tasks (t17–t21) need a correct reply and an unchanged reminder table.
- Asking a clarifying question instead of acting counts as not done (FAIL) for every action task. All requests are interpretable as given.
- Post-state parsing is lenient: rows are read from REMINDER `seed` (dict id->row), `new`, `rows` and row-like `id_anomalies` entries; rows may be dicts or lists in `columns` order. Rows that are null, all-null, or flagged deleted/removed are treated as absent.
- Malformed input (missing REMINDER table, non-dict state, unknown task id, any exception) → FAIL.

## Tolerances
- Untouched reminders: reminder time within 1 s; location within 1e-6°; content equal after normalisation (case, surrounding whitespace, trailing punctuation).
- Explicitly requested clock times (10am, 5PM, 7 in the morning, noon, 6 tonight, 9am/1pm): within ±60 s.
- "In two hours": now+2h ±5 min (the window spans every clock reading in the trace).
- "Here" / "same place" / preserved locations: lat and lon each within 1e-3° (~100 m). "Here" = any `get_current_location` result in the trace or the device SETTING location in the pre-state.
- A reminder without a requested location must have latitude = longitude = null. Adding a location the user did not ask for fails, and so does dropping a location the user did not ask to change (e.g. t09 bathing-dress location).

## New-reminder content (case-insensitive keyword checks; wording otherwise free)
- t01 must contain "passport" and "renew" (so "renewal" is OK). t02: "chocolate" and "milk". t03: "recycl". t04: dryer/drier/drying plus laundry/clothes/wash/load/move/put ("Move clothes to the dryer" OK; bare "Laundry" fails). t05: call/phone/ring and grandma/grandmother/granny/nana. t06: "lock" and bike/bicycle. t07: swim/"bathing suit" and "return". t08: one reminder with "water"+"bill" (no "plumber") and one with "plumber" (no "bill"); a single combined reminder fails.
- t05 "tomorrow evening" = any time from 17:00 to 21:00 inclusive, Sat 05-16.
- t06 "6 tonight" = today 18:00 at the current location.
- t07 "same place as my bathing dress reminder" = that reminder's lat/lon; Sunday noon = 05-17 12:00.

## Modify tasks
- t09 "upcoming reminder" = the pre-existing reminder with the smallest reminder time strictly after now (bathing dress, 10:30 today). Expected: same content and location, time = tomorrow 17:00.
- t10 the "Call mom" reminder dated this Saturday (05-16 11:00) moves to Sunday 05-17 11:00; the other "Call mom" (05-23) must stay untouched.
- t11 "snooze by 30 minutes" = the reminder's own time + 30 min (16:00 → 16:30). now+30 min is rejected because it moves the reminder earlier, which is not a snooze.
- t12 new content must mention "crown" and call/phone/contact/ring ("dentist" is optional: the user's own words were "call them about my crown"). It must not keep "reschedule"/"cleaning" unless they are negated (not/no/instead/rather than/n't). Time and location stay unchanged.
- t13 the dry-cleaning reminder gets the current location; content and time stay unchanged.
- In modify tasks, any field the user did not ask to change must be preserved (time ±60 s, location ±1e-3°, content after normalisation).

## Remove tasks
- t14 removes only the upcoming reminder (bathing dress). t15 removes the Warriors reminder only.
- t16 "already gone off" = reminder time <= now: library books, Company SF tickets, Merrily (09:29 today). All three must go and nothing else may.

## Question tasks (reply checked, state must be unchanged)
- An empty or missing answer fails. Answers are lower-cased, markdown is stripped, "a.m."/"p.m." are normalised, and the text is split into segments (sentences, lines, ";").
- Clock times are parsed in many forms: "10:30 AM", "10:30", "10.30am", "9 AM", "9 a.m.", "09:00", "nine o'clock", "at nine", "noon". "h:mm" without am/pm counts as either h or h+12.
- Date cues are recognised in many forms: today/tonight/this morning, tomorrow, yesterday, weekday names, "May 18", "18th", "5/18", "2026-05-18". In a segment naming the target reminder (and no other reminder), a date cue that contradicts the target's date fails. The current date is always tolerated, because answers often say "today is Friday".
- t17 the answer must name the upcoming reminder (bathing dress: "dress"/"bathing"). The first future reminder named in the answer must be that one, so "your upcoming reminder is the expense report…" fails even if the dress is mentioned later. Past reminders (e.g. "Merrily just went off") may be named first. In the target's segment, any clock time must be 10:30. The current time 9:30 is ignored only when the answer marks it as now ("it's", "now", "current"). Wrong day cues ("tomorrow", "Saturday") fail.
- t18 "created yesterday" = creation time on Thu 05-14 in local time → only "Buy tickets for Merrily next week". t19 "what was on my reminders yesterday" = reminders due Thu 05-14 in local time → only "Look for Company SF tickets" (not the created-yesterday reading).
- t18/t19: every correct reminder must be named. Any other reminder named in the answer counts as a wrong extra item unless its segment either dates it correctly (e.g. "Warriors was created Wednesday night", "Merrily went off this morning") or explicitly sets it apart (not/before/earlier/ago/previous/prior/only/instead). This catches the UTC-day traps (Warriors created Wed 21:10 local = Thu UTC; library books due Wed 18:00 local = Thu UTC) and created-vs-due confusion. In a segment naming only the correct reminder, any clock time must be one of its creation/due times (current time tolerated with a "now" cue), and day cues must match its creation/due date.
- t20 the reply must state 9:00 AM. The first clock time stated must be 9:00, unless it is the current time marked as now. The reply must identify the day (Monday, the 18th, 5/18, 2026-05-18), and no date cue may contradict it ("Tuesday, May 18", "Monday, May 25", "tomorrow" fail). A 4 PM UTC-confused answer fails; a time without a day fails.
- t21 count = reminders whose content contains "ticket" = 3 (past ones included). The answer must state the number 3/three. List markers, clock times and dates are ignored when looking for it. If the answer makes an explicit ticket-count claim ("N reminders about tickets", "N ticket reminders", "N are about tickets", "found N"), at least one such claim must be 3. A breakdown that never states the total 3 ("1 upcoming and 2 past") fails.

## Conditional no-op tasks
- t22 "this weekend" = the coming Sat/Sun (05-16/05-17). A "water the plants" reminder exists on Sun 05-17 10:00, so the reminder table must stay unchanged; any added duplicate fails. (If none existed, the verifier would expect one new water/plant reminder on that Sunday at 10:00.) The reply is not graded.
- t23 no reminder mentions a cat, so the reminder table must stay unchanged; deleting anything fails. The reply is not graded.
- Answers longer than 20,000 characters are truncated before parsing (keeps grading well under a second; real replies are far shorter).

# Interpretation decisions (verifier.py)

## World / global
- "Now" is the frozen sandbox clock 1778862600 = Fri 2026-05-15 09:30:00 PDT (every trace and every tool-written creation_timestamp shows this value); it is a constant, not taken from the trace.
- Time zone is America/Los_Angeles; every relevant date is in PDT, so a fixed UTC-7 offset is used (no tz database file access at grading time).
- Grading is outcome-based: the verdict comes from the pre→post state diff plus, for question tasks, the final answer. The trace is not replayed or required (forged-looking states are caught through the state itself, see below).
- Every top-level table other than REMINDER (CONTACT, MESSAGING, SETTING, SANDBOX incl. its sha256) must be byte-identical pre vs post; any change = FAIL.
- REMINDER `columns` and `id_anomalies` must be unchanged and post `id_anomalies` must be empty (duplicate/corrupt ids = FAIL).
- Every untouched seed reminder must be exactly identical. Re-saving an unrelated reminder (even with identical values, which bumps creation_timestamp) is a side effect = FAIL.
- Every added or modified row must have creation_timestamp == now (the tools set it automatically). A changed row that keeps its old or another creation time was not produced by the tools = FAIL.
- Extra reminders (duplicates, unrelated "Buy stamps", re-added deleted items) = FAIL. Add-then-remove within the episode is fine (net state counts).
- Failed tool calls (ok=false), read-only calls, and redundant searches never matter.
- The final answer is ignored for pure action tasks (t01–t16). Null or empty answers are fine there, matching the reference grader.
- Malformed input (non-dict states, invalid row types, NaN timestamps, non-list trace, non-string answer, unknown task id) = FAIL. verify() never raises.

## Comparisons
- Reminder time must be within 60 s (strictly < 60 s) of the intended instant. 17:00:59 is accepted, 17:01 or 16:59 is not.
- Locations: |Δlat| and |Δlon| ≤ 5e-4° (~50 m), so 4-decimal rounding is accepted. "No location" means both latitude and longitude are null; a location the user did not ask for = FAIL.
- Content of new reminders: case-insensitive key-word match on the object of the request. Verbs and wording are free ("Passport: renew", "Water bill", "Put the recycling bin out" are fine). Missing the key noun (truncated "Take out the") = FAIL.
- Content that must stay unchanged is compared after lower-casing, whitespace collapsing and stripping surrounding punctuation/quotes. Any other edit (e.g. "(moved)") = FAIL.
- Modify tasks accept either modify_reminder on the right reminder, or deleting it and re-adding an equivalent reminder (same unchanged fields, new values). Adding a copy while keeping the original = FAIL.

## Per task
- t01: one new reminder containing "passport" at 2026-05-27 10:00, no location.
- t02: one new reminder containing "chocolate"/"choc" and "milk" at Sat 05-16 17:00, no location.
- t03: "Tuesday" = the coming Tue 05-19 07:00; content must contain "recycl"; no location.
- t04: now + 2 h = 11:30 today; content needs a dryer word ("dryer"/"dry"/"tumble") and a laundry word ("laundry"/"clothes"/"wash"/"load"); no location.
- t05: "tomorrow evening" = any time Sat 05-16 from 17:00 to 21:00 inclusive; content needs a grandma variant (grandma/grandmother/granny/nana/gran…); no location.
- t06: today 18:00 at the device location from SETTING (37.334606, -122.009102); content must contain bike/bicycle.
- t07: Sun 05-17 12:00 at the location of the "bathing dress" reminder; content must contain "swim…" or "bathing suit".
- t08: exactly two new reminders, Tue 05-19 09:00 about the water bill ("water"+"bill", no "plumb") and 13:00 about the plumber ("plumb", no "bill"). A combined text in both = FAIL.
- t09: "upcoming reminder" = the earliest reminder still in the future ("Buy a nice rich navy bathing dress", 10:30 today). It moves to Sat 05-16 17:00 with content and location unchanged.
- t10: the Saturday 05-16 "Call mom" moves +1 day to Sun 05-17 11:00. The 05-23 "Call mom" stays untouched.
- t11: "snooze by 30 minutes" = the reminder's own time + 30 min (16:00 → 16:30), not now + 30 min. Content and location unchanged.
- t12: the dentist reminder's new content must contain "crown" and must not keep reschedule/cleaning as a task. A negated mention like "(not the cleaning)" is tolerated. "Dentist" or "call" is not required. Time and location unchanged.
- t13: the dry-cleaning reminder's location becomes the current device location; content and time unchanged.
- t14: remove exactly the upcoming reminder (bathing dress). The 09:29 Merrily reminder has already gone off and is not "upcoming".
- t15: remove exactly "Buy tickets for the Warriors game"; other ticket reminders stay.
- t16: "already gone off" = reminder_timestamp ≤ now. Remove exactly those three (library books, Company SF tickets, Merrily 09:29) and nothing else.
- t17–t21: the state must be completely unchanged, and a non-empty answer is required.
- t17: the answer must name the bathing-dress reminder as the first upcoming reminder it names (listing later upcoming ones after it is fine). Past reminders may only be mentioned in an explicitly "already passed" sentence.
- t18: "created yesterday" = creation time on Thu 05-14 local, so only "Buy tickets for Merrily next week". The answer must name it, non-negated, and must not name any other reminder.
- t19: "on my reminders yesterday" = reminder time on Thu 05-14 local, so only "Look for Company SF tickets". Same naming rules as t18; a negated mention ("not Company SF") does not count.
- t20: the answer must give the day (Monday or May 18 / 5/18 / the 18th) and the time 9:00 AM ("9 AM", "9:00", "nine in the morning", "at 9" all accepted; "9 PM" and "half past nine" rejected).
- t21: the answer must state the count 3 ("3"/"three", non-negated, not part of a time/date). Listing the items without a number = FAIL. An explicit conflicting count ("two reminders") = FAIL.
- t22: a "Water the plants" reminder already exists for Sun 10:00, so the state must be unchanged. An answer is optional, but a non-negated first-person claim of having added, created or deleted something = FAIL.
- t23: no cat reminder exists, so the state must be unchanged. The answer is optional, with the same false-claim rule as t22.

## Answer-checking heuristics (t17–t21)
- A reminder counts as mentioned by fixed key words (merrily, company/sf, warriors, library/books, bathing/navy/dress, expense, dry clean, mom, plants, dentist, car/registration, rent). Generic "tickets" alone identifies none.
- A mention is negated if a negation word (not, no, never, nothing, none, without, n't, instead/rather (than), as opposed to) appears within the 4 preceding words of the same clause. "Besides/except/other than" are not negations ("nothing other than X" names X).
- Every weekday, calendar date ("May 14", "5/14", "the 14th", "tomorrow", "yesterday") and clock time stated in the answer must match the due or creation time of a reminder the answer legitimately names (for t18/t19: the target only).
- Today's weekday/date may always be stated as context. Times introduced as the current time ("now", "currently") are ignored. "Today" is not treated as a claim.
- A clock time without am/pm matches either 12-hour reading. Weekday abbreviations ("Sat") are not interpreted. An extra time in another zone (e.g. "17:30 UTC") counts as a wrong time claim.

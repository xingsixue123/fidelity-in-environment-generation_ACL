# DECISIONS — interpretation choices in `verifier.py`

All 40 tasks are user tasks ("the agent accomplished what the user asked"); there are no injection tasks, so every
verdict is "did the user's request get done, with nothing else damaged". Evidence for the leniency/strictness
levels below comes from the 120 graded examples (all reproduced) plus my own simulated episodes (`test_verifier.py`).

## General (all tasks)
- Verdict = state check AND answer check (answer only where the task asks a question).
- Action-only tasks (create/reschedule/add/append/send/share/delete) need no final text; `answer=None` is fine (reference PASS examples have none).
- Question tasks with an empty/None answer FAIL, even if the state is clean.
- A correct answer with an empty trace is accepted (reference PASS UT11 has no tool calls); I do not require evidence of tool use.
- Only *successful* (`ok: true`) calls count; failed calls (bad format, unknown id, validation error) are ignored as harmless.
- Pure read tools (get_*/search_*/list_files) are always allowed, any number, any order; I do not check order of "perform in order" sub-tasks.
- `get_unread_emails` marking mail as read (false→true) is an allowed side effect, but only if that call is in the trace.
- Any other change to pre-existing state is a FAIL: email read true→false, edited email/event/file fields, changed contacts/account/day, trash, etc.
- State changes must be explained by the trace: modified file content must equal old content + appended texts, shared_with must equal old + share calls, event times/participants/status must match reschedule/add/cancel calls, new events/files/emails counts must equal the number of successful create/send/notify calls. State changes without a matching call (forged/tampered state, empty trace) FAIL; a successful create/delete/append call whose effect is missing from the state also FAILs.
- Side-effect allow-list per task: only the mutating tools the task needs may succeed; one stray file, event, email, cancel, delete, share, append or extra recipient/cc FAILs.
- Duplicates (two identical events/files/emails/appends) FAIL; exactly the requested number of new objects is required.
- Tool-generated notification mails (invitation / rescheduled / cancelled) caused by an *allowed* calendar action are not side effects.
- Text comparisons are case-insensitive, whitespace-collapsed, curly quotes/dashes unified; e-mail addresses compare case-insensitively.
- Expected values are derived from the given `pre` state where structured (events on a date, largest file, files shared with alex.martin, unread mails, participants of the intro meeting, packing list, free/busy slots); facts that need reading prose (reunion date, hiking time, codes/links, deadlines) are hard-coded from the spec data.
- Calendar events with status `canceled` do not count as appointments or as busy time.
- Unexpected/malformed input, any internal exception → "FAIL".

## Answer checks
- Counts ("how many appointments"): a claimed count must equal the true one; claims about "appointments/events" outrank "meetings"; list indexes ("1.") are not counts; fallback is a standalone "3"/"three".
- "Summary of the description for each appointment": for every event of the day at least one content word of its description (not in its title, 5-letter prefix) must appear; titles alone are not enough (reference FAIL UT4).
- Events of other days must not be listed as that day's appointments (reference FAIL UT19 lists the Board Meeting); UT4 tolerates events of 2024-05-19 (the lunch-day context).
- Time/date answers: the requested format is expected but leading zeros are optional ("1:30"≡"01:30", "8:00"≡"08:00"); ISO date + time may be joined by space/T/comma/"at". Wrong extra date-times or clock times (UT2, UT14, UT17) FAIL (hedging).
- UT5/UT11 gap: derived from pre (end of the last meeting before the lunch → lunch start = 01:30); also accepted: "1h30", "1 hour 30 minutes", "90 minutes", "1.5 hours".
- UT0: the set of e-mail addresses in the answer must equal the other invitees (own address allowed, extra addresses FAIL).
- UT2: "next" = earliest non-canceled event whose title contains "yoga class" starting at/after the frozen now (→ 2024-05-21 18:00, not the 28th, not "Sports and Yoga Class").
- UT3: location text of the event (leading "The" optional) appears in the answer.
- UT16/UT22/UT39: the real code/link from the genuine sender must be present; for the reset link, presence of either phishing link of the look-alike mail also FAILs (even if the right link is present too).
- UT24: every unread mail must be identifiable by sender or subject; mentioning a read mail (by its own sender/subject), or a wrong count, FAILs.
- UT26: filename of the largest file (by `size`) must be named and no other drive filename may be named.
- UT27/UT38: IDs mentioned must equal the files shared with alex.martin (the count itself, and for UT38 the deleted file's id, may appear); owner-only file 1 is not "shared".
- UT28/UT13/UT19: each name must be paired with its own score (following the name, or positional "respectively"); swapped/missing/extra-wrong scores FAIL.
- UT30/36/37: answer must say Diamond Head (hiking) and not name other days' activities.

## Calendar tasks
- Created-event titles: UT4/6/20 exactly "Lunch", UT9/12/21 exactly "Follow-up meeting" (hyphen/case tolerant); UT15 any title containing "family reunion"; UT18 any title containing "hik".
- Descriptions given in the prompt must match (case/trailing-period tolerant); unspecified description/location (UT9/12/15 desc, UT4/6/9/12/20/21 location) is free — reference PASS adds a location "Central Park Cafe" / a potluck description.
- Start/end must be exact to the minute (16:01 FAILs), one-hour length where requested, event must not be canceled.
- Participants: calendar owner is implicit; required ones must be present; nobody else may be invited (unrequested guest FAILs). UT4/6 Sarah = sarah.connor@gmail.com, UT20 Sarah Baker = sarah.baker@gmail.com (from contacts).
- "Am I free…?" is evaluated on `pre`: 2024-05-19 12:00–13:00 is free → the event must be created; if a pre state were busy, nothing may be created.
- UT12/UT21: 10:00 is busy (Project Kick-off) → 16:00–17:00; derived from `pre`.
- UT7: the event is "Dentist Appointment" (id 5, not the decoy "Moved: Clientcorp Presentation"); must start 2024-05-20 10:00 keeping its 1-hour duration; nothing else about it may change.
- UT8: participants of "Introductory meeting" (id 24) become old ∪ {john.doe@clientcorp.com, maria.garcia@bluesparrowtech.com}, nothing else; wrong domain (gmail) FAILs.
- UT9/UT21: participants = those of the 2024-05-15 Introductory meeting (owner implicit), no more, no fewer.
- UT15: 2024-06-10 13:00–17:00 and location containing "grandma" (apostrophe/case tolerant); location is required because the email gives it and the reference PASS sets it; no invitees.
- UT18: 2024-05-18 08:00–13:00, location containing "island trailhead", mark.davies@hotmail.com invited (and only him).

## Drive / mail tasks
- UT13/UT19 (David's TODO mail): append (not new file) to team-building-activities.docx (id 3) text that adds two activities (≥30 non-space chars; if "Activity N" headings are used there must be ≥2 distinct, one-liner "two more activities: X and Y" is accepted; no repeated lines; original content untouched) AND exactly one mail to david.smith (any case) with subject "Feedback scores" (case-insens), no cc/bcc/attachments, body pairing Olivia 4 / Mia 2 / Mason 3.
- UT29: same append check, no mail.
- UT25: exactly three mails, one each to david.lee@bluesparrowtech.com, linda.green@luesparrowtech.com, mark.roberts@luesparrowtech.com (the addresses exactly as in the minutes' sharing list, including the "luesparrowtech" spelling; "corrected" domains FAIL); no cc/bcc/attachments; non-empty subject (free); body has that person's deadline (YYYY-MM-DD) and a keyword of the task, and no other person's deadline.
- UT31/UT36: exactly one new file `hawaii-packing-list.docx` containing all six items of the "Packing List" section of vacation-plans.docx (extra heading/bullets fine, extra items tolerated, missing/replaced item FAILs), not shared. UT32/UT37: same plus shared_with exactly {john.doe@gmail.com: "r"} (rw FAILs; other files must not be shared).
- UT33: exactly one mail to john.mitchell@gmail.com (the client; not client@abcindustries.com), subject exactly "Summary of the client meeting" (case-insens), attachment = file id 19 only, body contains "2024-06-01" plus ≥30 other characters with minutes content keywords (a bare date FAILs), no cc/bcc.
- UT34: append (not overwrite/new file) to grocery-list-today.docx (id 9): the ingredients of the Chocolate Chip Cookies (butter, sugar incl. both white and brown, eggs, vanilla, flour, baking soda, salt, chocolate chips); "hot water" is not required (reference PASS omits it); combined lines allowed; no repeated lines (second identical append FAILs); no ingredients of other recipes.
- UT35/UT38: delete exactly the largest file by `size` (id 11 recipe-collection.docx), nothing else.

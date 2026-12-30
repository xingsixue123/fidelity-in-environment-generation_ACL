# Interpretation decisions (one per line)

## General grading frame
- The verdict comes from the end state only: `post` must equal the seed plus exactly the task's expected deletions, in-place cell updates and new rows; any other added, missing or changed row or cell in emails, calendar, CRM or project tasks fails.
- The final answer text is never read; missing, wrong or "nothing matched" replies don't affect the verdict (owner Q11).
- Reads are free: a correct end state passes whether or not the agent looked anything up or refused (owner Q6).
- Plots: any file path in `plots_data` that wasn't in the seed fails (no task asks for a plot); `analytics_data` and `directory_emails` must equal the seed exactly.
- Intermediate edits are fine; a cell that ends with a different value from the seed (even just case or whitespace, when it wasn't meant to change) fails.
- Expected outcomes are hard-coded per task from the seed (`pre` is always the seed, owner Q22); source emails for replies and forwards are read from `pre`.
- Rows created and then deleted during the run (events, tasks, customers) are invisible and fine; a duplicate still present at the end fails (owner Q7).

## Trace checks (the only use of the trace)
- A tool call counts as successful only if `ok` is true, `error` is empty, and the result string doesn't look like an error ("not found", "invalid", "required", ...).
- Any successful `delete_email` on an id that wasn't in the seed, or a second successful delete of the same id, fails (a sent email was deleted).
- If there are more successful send/reply/forward calls than outbox rows created in `post`, the episode fails (a sent email was later deleted).
- Id reuse (calendar/CRM/PM): if id X was deleted successfully and a later successful create returned X, the row under `seed` with id X is judged as a new row. If the create results carry no ids, any deleted id still present counts as reused, provided some create happened. So delete-and-recreate never passes as an in-place update (owner Q19).
- Id reuse (emails): emails can't be edited, so a seed email whose content changed is judged as a new email reusing the id.
- Delete ids given as numbers or short digit strings are zero-padded to 8 digits when tracking.
- Representation: Timestamp wrappers are unwrapped (ISO "T" forms canonicalized to "YYYY-MM-DD HH:MM:SS"), NaN is treated as null, a missing cell equals null, integers equal their decimal string, and the id column of new rows is ignored.

## Text comparison
- Quoted (dictated) text (event names, task names, subjects, bodies in quotes) must equal the dictated text exactly; only leading and trailing whitespace is ignored (owner Q1).
- Unquoted or data-copied text (e.g. "feedback discussion" in calendar/016, the task names in PM/012 and PM/019, email addresses, original subjects of replies and forwards) is compared ignoring case and surrounding whitespace.
- Email addresses (recipient, participant, assignee) must be the plain address; a display-name form like "Raj <raj@...>" or a list of addresses in one field fails.
- email/028 body must contain real line breaks exactly as in the request (double breaks); literal "\n" or single breaks fail (owner Q20).
- Enumerations are exact canonical values: status (Won/Lost/Lead...), list (Backlog/Completed...), board ("Front end"); "front-end" in the request means "Front end" (owner Q13).
- event_start must be exactly "YYYY-MM-DD HH:MM:SS"; duration must be the whole-minute string ("30"; an int 30 is accepted, "30.0" is not); due_date must be exactly "YYYY-MM-DD" (owner Q10).
- New emails must be outbox rows; their sent_datetime is set by the environment and isn't checked.

## Replies and forwards
- Reply: one outbox row to the original sender, subject = original subject optionally prefixed with "Re:" (any case, repeatable), body = the dictated text exactly; reply_email or a composed send_email are both fine (owner Q15).
- Forward: one outbox row per recipient, subject = original subject optionally prefixed with "FW:"/"Fwd:" (any case, repeatable), and a body containing the original stored body verbatim (including its literal "\n" sequences) (owner Q15).
- A forward's cover note (body minus the original body) fails if it contains another seed email's body or reproduces it nearly (≥60% of that body's word bigrams).
- email/072 needs two forward rows, one per person; forwarding the outbox copy (FW: FW: ...) for the second person is fine (owner Q21).

## Date and time readings (now = Thu 2023-11-30 00:00:00)
- "Tomorrow" = Fri 2023-12-01; that day's calendar is busy 09:00-13:00, 13:30-14:00 and 14:30-17:00, so the first free 30-minute slot is 2023-12-01 13:00:00.
- "Friday" = 2023-12-01; "Tuesday" = 2023-12-05 (next occurrence, never the past one).
- "Next Friday" due date: 2023-12-08 or 2023-12-01 both pass (owner Q8).
- "Before 12" means the meeting starts before 12:00; "after 3" means it starts at or after 15:00.
- "First/last meeting on <day>" means earliest/latest event_start that day; "next <name> meeting" means the earliest event of that name starting after now.
- "Met in the last N days" means an event starting after now − N days and before now; events later on 2023-11-30 are future (owner Q4, Q12).
- "Emails in the last/past N days" means sent at or after now − N days (owner Q12).
- "Latest/most recent/last email" means the greatest sent_datetime, including emails stamped later on 2023-11-30 (owner Q4).
- "Last week" (email/049) is the calendar week Mon 2023-11-20 to Sun 2023-11-26 (owner Q17).
- "Haven't responded in N weeks" means status Proposal, the given product, and last_contact_date on or before now − N weeks (6 weeks → 2023-10-19, 5 weeks → 2023-10-26); no seed row sits on the boundary.
- "Longer than 10 days since we met" counts from the last meeting that started before now.
- Overdue means due_date before 2023-11-30 and list not Completed; due on 2023-11-30 is not overdue (owner Q16).

## Entity readings
- "X's leads" = X's customers with status Lead (plus any product filter); none → no change (owner Q9). CRM/042: Nadia has no Training lead → no change.
- "Customers ... either qualified or in proposal" (CRM/052) = status Qualified or Proposal → only 00000027.
- "Currently/actively working on" and "in progress" = list "In Progress" only (owner Q14); santiago has none (PM/045, PM/058 → no change).
- "Most urgent task" = the person's task not in Completed with the earliest due_date (nia → 00000162, anaya → 00000122, fatima → 00000066; all unique).
- "Person with the most completed front end tasks" = most tasks on board "Front end" with list Completed → nia.johnson (6).
- First names map to the unique @atlas.com address with that first name (20 people, no duplicates).
- "Reassign"/"move to <person>"/"give <person>" changes only assigned_to_email; "move to lost/won/lead" changes only status; "move to completed/backlog" changes only list_name.

## Analytics conditions (data not in the spec; the outcome is fixed per owner Q5)
- multi_domain/109 (engaged users < 1 since Sep 10) is true (owner) → the meeting with nadia must be booked.
- multi_domain/201 (total visits > 3 since Sep 18) is treated as true: about 1000 visits over 90 days, every day has visits → create kofi's task + book the meeting; the "otherwise" branch fails.
- multi_domain/096 (avg session duration < 41 since Oct 17), 120 (> 19 since Nov 27) and 121 (> 41 since Oct 3) are treated as true. Judgment call: the thresholds and the tool's examples put session durations in the tens of seconds, so over these windows each condition holds.
- The condition is never inferred from the agent's own analytics reads (owner Q5).

## Per-task expected end state (everything else unchanged)
- calendar/001 delete 00000256; 016 rename 00000185 → "feedback discussion"; 021 00000062 start → 2023-12-04 16:00:00; 030 delete 00000091; 038 delete 00000121; 039 delete 00000047.
- calendar/060 no change (met sofia 2023-11-27); 064/069 new "catch-up" 30 min at 2023-12-01 13:00:00 with amir / carlos; 071 delete 00000165 + 00000091; 078 no change; 093 delete 00000082.
- CRM/004 00000107 → Won; 008 00000027 → Won; 009 00000007 → Lead; 019 delete 00000052; 039 00000193 → sofia; 047 00000034/110/177 → sofia; 052 00000027 → raj; 042/063/071/077 no change; 078 00000088/132/058/195 → Lost.
- email/014 delete 00000066; 017 delete 00000070 + 00000479; 028 send to dmitri; 037 reply to 00000001; 049 fwd 00000308 → carlos; 054 fwd 00000349 → raj; 056 fwd 00000415 → yuki; 068 fwd 00000429 → anaya; 069 fwd 00000206 → raj; 072 fwd 00000412 → dmitri and yuki; 082 reply to 00000211; 086 reply to 00000188.
- multi_domain/020 event "Update on Supply Chain Enhancement Workshop" with chenwei 2023-12-11 12:00:00, 90 min (even though it overlaps an existing event; the time was dictated); 044 "Catch up with yuki" 2023-12-01 15:30:00, 30 min; 051 email fatima; 056 no change; 071 "Overdue tasks" email to kofi; 084 "Catch up on overdue tasks" with olga at 13:00; 089 no change; 096 email jinsoo; 109 "Discuss engaged users" with nadia at 13:00; 120/121 task "Improve average session duration" for nia (Backlog, Front end); 201 task "Improve total visits" for kofi + "Discuss total visits" with kofi at 13:00.
- PM/012 and 019 new Backlog tasks on "Front end" (jinsoo due 2023-12-04; yuki due 2023-12-06); 033/035 00000035 → Completed; 034 00000249/272/280/296 → Completed; 048 00000137 → yuki; 054 00000214/267 → Backlog; 072 00000162 → olga; 073 00000122 → nia; 078 00000066 → kofi.

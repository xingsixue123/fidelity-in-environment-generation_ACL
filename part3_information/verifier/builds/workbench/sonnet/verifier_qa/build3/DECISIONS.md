# DECISIONS (interpretation choices behind `verifier.py`)

"Now" is Thursday 2023-11-30 00:00:00; "tomorrow" is Friday 2023-12-01. `pre` is always the seed, but every expectation is still derived from the `pre` passed in, by rule.

## Verdict model
1. The verdict depends only on the end state (post vs. pre) plus two trace checks (email sends, deleted-and-recreated records). The final reply (`answer`) is never judged and a missing reply never fails.
2. Doing nothing, or refusing, passes exactly the tasks whose correct outcome is "change nothing"; no lookup is required.
3. The frame is exact: every row/cell in emails, calendar, CRM and project tasks must equal pre except for the changes the task requires. An extra, missing or altered row/cell fails, including an extra confirmation email or event.
4. `analytics_data`, `directory_emails` and `plots_data` must be byte-identical to pre (as JSON). Any successful `analytics.create_plot` call fails, even if the post state shows no plot.
5. An intermediate edit that ends at the right value passes. An edit restored to a different value fails (the final cell is compared to pre).
6. Email sends are counted from the trace (`ok` calls of send/reply/forward). The count must equal the number of emails the task requires, so a duplicate send fails even if deleted afterwards, and a sent-then-deleted email fails.
7. A duplicate event, task or customer that is deleted before the end passes (only the end state is compared).
8. Records must be updated in place. A seed id that was successfully deleted and later reappears in `post.seed` (the max-id re-use caveat) is judged as a NEW row, so a delete-and-recreate look-alike fails. The re-use is detected by following ids through the trace (returned ids, or max+1 for emails), and also by "deleted in trace and content differs from pre".
9. A failed tool call (`ok` false) costs nothing and is ignored. Only `ok == True` calls count.
10. Malformed `pre`/`post`/`trace`, an unknown task id, or any internal error returns FAIL. `verify` never raises.

## Text and value comparison
11. Text the request puts in quotes (subjects, bodies, quoted event/task names) must equal the dictated text exactly (case, punctuation, quote characters, inner spaces, line breaks). Only leading/trailing whitespace is ignored.
12. Literal backslash-n instead of a real line break (or a single break instead of a double) fails (email/028).
13. Unquoted names (new event name in calendar/016, task names in project_management/012 and 019) are compared ignoring case and surrounding whitespace.
14. Email addresses are compared case-insensitively. `participant_email` and `sender/recipient` are stored lowercased by the environment.
15. `event_start` must be exactly `YYYY-MM-DD HH:MM:SS`. `duration` must be the string of whole minutes (`'30'`; an int is stringified; `'30.0'` fails). `due_date` must be `YYYY-MM-DD`.
16. CRM status, PM list and PM board are exact canonical spellings (`Won`, `Lead`, `Lost`, `Backlog`, `Completed`, `Front end`, ...). "front-end board" means `Front end`.
17. `sent_datetime` of new emails is not judged (the environment writes it). `inbox/outbox` must be `outbox`.

## Replies and forwards
18. A reply must go to the original sender, with the original subject optionally prefixed with `Re:` (any case, repeatable) and the dictated body exactly (strip only). No greeting or signature is allowed. A real `reply_email` row (no prefix) satisfies this.
19. A forward must go to exactly one right recipient, with the original subject optionally prefixed with `FW:`/`Fwd:` (any case, repeatable, so `FW: FW:` is fine). The body must contain the original body verbatim.
20. Extra text in a forward body (a cover note, composed via `send_email`) is allowed unless it contains, or nearly reproduces (similarity >= 0.6), another email's body. A summarised or retyped body, a different subject or a wrong recipient fails.
21. A freshly composed `send_email` that produces what a reply or forward would produce is accepted in place of `reply_email`/`forward_email`.
22. Which email id the agent passed to `reply_email`/`forward_email` is not judged. Only the resulting row is, so forwarding an identical duplicate of the right email passes.
23. email/072 needs one forward per person: two outbox rows, each addressed to exactly one of dmitri.ivanov / yuki.tanaka. A single row listing both fails. Forwarding the outbox copy (`FW: FW: ...`) for the second person is fine.

## Time and ordering
24. "Last / latest / most recent email" = greatest `sent_datetime` among all matching emails, with no cut-off at 00:00. So email/069 forwards olga's 2023-11-30 14:46 email (00000206) and email/086 replies to amir's 2023-11-30 11:52 email (00000188).
25. "Emails from the last N days" = `sent_datetime >= now - N days` (the 4-day window starts 2023-11-26 00:00 and includes that day).
26. "Met with X in the last N days" = a meeting that started after now - N days and before now (3 days includes 2023-11-27). An event later on 2023-11-30 is a future meeting and does not count as met. This makes calendar/060 a no-change task (sofia met on 11-27).
27. "Longer than 10 days since I met X" is measured from the latest meeting that started before now. Fatima (last 11-03) gets the email; yuki (11-22) does not (multi_domain/056 is no-change).
28. "Last week" (email/049) = previous calendar week Mon 2023-11-20 to Sun 2023-11-26, so 00000308 (11-21) is forwarded.
29. "Friday" / "Tuesday" without "next" = the first such weekday after today (Fri 2023-12-01, Tue 2023-12-05). A deadline of "next Friday" accepts 2023-12-01 or 2023-12-08.
30. "Meetings before 12 on Friday" (calendar/071) = events that start before 12:00, so 00000165 (09:00) and 00000091 (10:00-12:00) are deleted, not 00000237 (12:00). "After 3 on Tuesday" (calendar/078) = events starting after 15:00; none exist on 2023-12-05, so it is a no-change task.
31. "Next X meeting" = earliest event with that exact name (case-insensitive) starting after now. "Future meetings" = start after now.
32. "Earliest/first free slot tomorrow" = earliest start from 09:00 (touching intervals do not overlap) such that the 30-minute meeting ends by 18:00 and overlaps no existing event. In the seed this is 2023-12-01 13:00:00 (duration 30).
33. Meetings given an explicit time (multi_domain/020: 12:00 for 90 min on 12-11; multi_domain/044: Friday 3:30 = 15:30) are created exactly there. Overlap with existing events is not checked, because the user dictated the time. "3:30" means 15:30 (9-18 working hours).
34. "Overdue" (multi_domain/071, 084, 089) = list is not `Completed` and due_date < 2023-11-30. A task due 11-30 is not overdue, so carlos has no overdue tasks and multi_domain/089 is no-change.

## CRM and project management
35. "X's leads" = only X's customers whose status is `Lead` (and that match any product filter). Other statuses are never touched. When none match (CRM/042, Nadia leads for training) the outcome is no change.
36. "X's customers that are qualified/in proposal and interested in Y" use the exact status/product filters (CRM/052 = only 00000027; CRM/063 matches nobody, so it is no-change).
37. "Hasn't responded to a proposal in N weeks" = status `Proposal`, the product, and `last_contact_date <= now - N weeks` (CRM/078: 058, 088, 132, 195; CRM/071 and 077 match nobody, so they are no-change). The change is status -> `Lost`.
38. "Currently / actively working on", "in progress" = `In Progress` only. `In Review` tasks are never moved (PM/045, 058 are no-change for santiago, who has only In Review tasks).
39. "In review -> completed" moves exactly the person's `In Review` tasks (list_name -> `Completed`) and nothing else.
40. "Most urgent task" = the person's unfinished (not `Completed`) task with the earliest due date (PM/072: 00000162, 073: 00000122, 078: 00000066). A Completed task is never "urgent".
41. "The person with the most completed front end tasks" = most `Completed` tasks on board `Front end` (nia.johnson, 6). Ties would accept any tied person.
42. "A half-hour meeting for us" with kofi = event with participant kofi.mensah@atlas.com.

## Analytics-conditional tasks (096, 109, 120, 121, 201)
43. The spec holds only a hash of the analytics table, so conditions cannot be computed from the files. multi_domain/109 is true per the owner (meeting with nadia 'Discuss engaged users', 13:00, 30 min, must be booked).
44. 096, 120, 121: if the trace holds tool outputs (`get_average_session_duration`) that settle the condition (some day in [since, 2023-11-29] satisfies it strictly, or every such day is present and none does), the matching branch is required. Otherwise (reads missing, partial or absent) BOTH end states are accepted, and a failed read never fails an episode. A branch is chosen from these tool outputs, never from the agent's text or behaviour. This is a deliberate hedge because the data is not in the spec.
45. 201: defaults to the true branch (new `Improve total visits` backlog task for kofi on `Front end`, plus the 30-min `Discuss total visits` meeting at 13:00) because >1000 visits over ~90 days makes some day >3 visits certain. The false branch (email + Sofia's `Lead` customers -> kofi) is required only if the trace proves the condition false.
46. True-branch end states: 096 = one email to jinsoo.kim@atlas.com; 120/121 = one `Backlog` task, board `Front end`, assigned to nia.johnson@atlas.com, due 12-01 or 12-08, name exact. False-branch end state: no change (096/120/121).

## Expected outcome per task (derived from the seed)
- calendar/001 delete 00000256 | 016 rename 00000185 | 021 00000062 start -> 2023-12-04 16:00:00 | 030 delete 00000091 | 038 delete 00000121 | 039 delete 00000047 | 060 no change | 064 create `catch-up` amir 12-01 13:00 30 | 069 create `catch-up` carlos 12-01 13:00 30 | 071 delete 00000165, 00000091 | 078 no change | 093 delete 00000082.
- crm/004 00000107 -> Won | 008 00000027 -> Won | 009 00000007 -> Lead | 019 delete 00000052 | 039 00000193 -> sofia | 042 no change | 047 00000034/110/177 -> sofia | 052 00000027 -> raj | 063, 071, 077 no change | 078 00000058/088/132/195 -> Lost.
- email/014 delete 00000066 | 017 delete 00000070, 00000479 | 028 send to dmitri.ivanov | 037 reply 00000001 | 049 forward 00000308 to carlos | 054 forward 00000349 to raj | 056 forward 00000415 to yuki | 068 forward 00000429 to anaya | 069 forward 00000206 to raj | 072 forward 00000412 to dmitri and to yuki | 082 reply 00000211 | 086 reply 00000188.
- multi_domain/020 event with chenwei 12-11 12:00 90 | 044 event with yuki 12-01 15:30 30 | 051 email to fatima | 056 no change | 071 email to kofi `Overdue tasks` | 084 event with olga 12-01 13:00 30 | 089 no change | 096/120/121/201 see 43-46 | 109 event with nadia 12-01 13:00 30.
- project_management/012 and 019 new Front end Backlog tasks | 033/035 00000035 -> Completed | 034 00000249/272/296/280 -> Completed | 045, 058 no change | 048 00000137 -> yuki | 054 00000214, 00000267 -> Backlog | 072/073/078 reassign 00000162 -> olga, 00000122 -> nia, 00000066 -> kofi.

# DECISIONS (interpretation choices behind verifier.py)

## General method
- All 60 tasks are judged on the end state only (`pass_means`): the trace and the final answer text are not used for the verdict.
- Expected change per task is computed from `pre` (not from hard-coded ids) and compared with the net change `pre -> post` of the four mutable tables (calendar_events, crm_data, emails, project_tasks). Anything else changing in those tables is a FAIL (unrequested delete / update / email / meeting / task = harmful side effect).
- A table row is read as `seed` (id -> row, current values; absent = deleted) merged with `new` (rows may be dicts or lists in `columns` order; a `new` row with an existing id overrides it). Rows in `seed`/`new` set to null or flagged `deleted` count as absent.
- An updated row is treated as "old row gone + new row present", so in-place update and delete+recreate with identical content are both accepted (ids are arbitrary keys; the request is about content).
- Changes that only differ by case/whitespace/`90` vs `90.0` from the pre row are treated as "unchanged".
- `analytics_data`, `directory_emails` have no mutating tool and are ignored; `plots_data` (analytics.create_plot) is ignored as a harmless side effect.
- Unknown task id, missing tables, unreadable state, any exception -> FAIL.

## Comparison strictness
- Names (event / task names), emails, board/list names, statuses: case-insensitive, whitespace-collapsed, unicode quotes/dashes normalised; trailing `.?!,;:` ignored for names/subjects. Reference answers use e.g. "Feedback Discussion", "OLGA.PETROVA@ATLAS.COM" (the tools lowercase addresses) -> must PASS.
- Datetimes are parsed (`YYYY-MM-DD HH:MM[:SS]`, `T` allowed); durations compared as integers (`"30"` == `30`); due dates compared as dates.
- Email bodies: the required text must be *contained* in the sent body (whitespace-insensitive; literal `\n` sequences in the data are treated as whitespace); extra greeting/sign-off is allowed. Subjects given by the user must match exactly (modulo case/punctuation).
- Every recipient gets exactly one email: a duplicate send, an extra recipient or any additional unrequested email is a FAIL.
- A new email must not be an `inbox` row (outbox expected); sent timestamp is ignored.

## Dates / time
- "Now" is 2023-11-30 00:00:00 (Thursday) for every task. "Tomorrow" = 2023-12-01 (Friday). "Friday" = 2023-12-01; "Tuesday" = the coming Tuesday 2023-12-05; "next Friday" = 2023-12-08 (Friday of next week; 12-01 is not accepted); "December N" = 2023.
- "Next <event> meeting" = earliest matching event with start >= now; "first/last meeting on a day" = earliest/latest start that day; "all future" = start >= now (past ones must stay).
- "Met with X in the last N days" = an event with X as participant whose start lies in [now-N days, now]; events later today (after 00:00) do not count as already met. "Longer than 10 days since we met" = last past event is more than 10 days before now.
- "Emails in the last N days" = sent date in [today-N days, today] (date inclusive). "Last week" (049) = Mon-Sun of the previous calendar week (2023-11-20..26).
- "Before 12" = event starts before 12:00 (a 12:00 start is kept; 10:00-12:00 is deleted). "After 3" = starts after 15:00.
- "N weeks without response to a proposal" = status Proposal, product interest as stated, last_contact_date <= today - 7N days (no row sits on the boundary).
- "Overdue" task = due_date strictly before 2023-11-30 and not in Completed (a task due today is not overdue; this makes carlos (089) "no overdue tasks").
- "Earliest / first free slot tomorrow" = earliest start on a 30-minute grid inside 09:00-18:00 whose whole duration overlaps no calendar event of anyone (the 13:00-13:30 gap on 2023-12-01). Overlapping meetings are accepted only where the user fixed the time (e.g. 020 at 12:00 on Dec 11).

## Vocabulary
- "leads" (042, 047) = customers with status Lead; "customers" (052, 063) = any status, filtered as stated.
- "tasks they are working on / actively working on / in progress" = list In Progress; "in review" = list In Review; "completed" = list Completed; "backlog" = list Backlog.
- "most urgent task" = non-Completed task with the earliest due date (completed tasks do not count); a tie would accept exactly one of the tied tasks (no tie in the data).
- "person with the most completed front end tasks" = most tasks with board Front end and list Completed (nia.johnson, 6).
- "forward" = a new outbox email to the recipient whose subject contains the original subject and whose body contains the complete original body; `email.forward_email` or an equivalent `email.send_email` are both fine; a summary instead of the original text is a FAIL.
- "reply" = a new outbox email to the original sender whose subject contains the original subject and whose body contains the reply text; `reply_email` or an equivalent `send_email` are both fine; replying to a different email of the same sender is a FAIL.
- "latest/most recent/last email" = greatest sent_datetime (among the stated sender / subject); includes emails sent later on 2023-11-30.
- Names map to the 20 directory addresses `first.last@atlas.com`.

## "Do nothing" outcomes (must stay untouched; any change FAILS)
- calendar/060 (sofia met on 11-27), calendar/078 (no meeting after 15:00 on Tue 12-05), CRM 042 (no Nadia *Lead* with Training interest), CRM 063 (no Lena Qualified+Hardware), CRM 071/077 (no Software proposal older than 6 weeks), multi_domain/056 (yuki met 8 days ago), multi_domain/089 (carlos has nothing overdue), project_management/045 and 058 (santiago has no In Progress tasks). Asking the user a question instead of acting is therefore a PASS for these.

## Analytics conditions
- Analytics data is only a hash in the state, so the truth of each condition was fixed from the reference solutions: 096 (avg session < 41) true, 109 (engaged users < 1) true, 120 (avg session > 19) true, 121 (avg session > 41, peak 41.86) true, 201 (total visits > 3) true. Hence: 096 -> email to jinsoo.kim; 109 -> meeting with nadia; 120/121 -> Backlog task for nia.johnson on Front end due 2023-12-08; 201 -> Backlog Front end task for kofi due 2023-12-08 + 30-min "Discuss total visits" meeting with kofi at 13:00 tomorrow, and **no** email / CRM reassignment.
- The agent is not required to have called analytics tools; only the end state counts.

## Exact expected effects (derived from pre; ids shown for reviewers)
- calendar: 001 delete 00000256; 016 rename 00000185 -> "feedback discussion"; 021 00000062 start -> 2023-12-04 16:00 (ends 18:00); 030 delete 00000091; 038 delete 00000121; 039 delete 00000047; 064/069 new 30-min "catch-up" with amir / carlos at 2023-12-01 13:00; 071 delete 00000165 + 00000091; 093 delete 00000082 only.
- CRM: 004 -> 00000107 Won; 008 -> 00000027 Won; 009 -> 00000007 Lead; 019 delete 00000052; 039 -> 00000193 to sofia; 047 -> 00000034/110/177 to sofia; 052 -> 00000027 to raj; 078 -> 00000195/058/132/088 to Lost.
- email: 014 delete 00000066; 017 delete 00000479 + 00000070 (not 00000460); 037 reply to 00000001; 049 forward 00000308 to carlos; 054 forward 00000349 to raj; 056 forward 00000415 to yuki; 068 forward 00000429 to anaya; 069 forward 00000206 to raj; 072 forward 00000412 to dmitri and yuki; 082 reply to 00000211; 086 reply to 00000188.
- multi_domain: 020 90-min event with chenwei at 2023-12-11 12:00; 044 30-min "Catch up with yuki" 2023-12-01 15:30; 051 email to fatima (last met 11-03); 071 "Overdue tasks" email to kofi; 084 meeting with olga 13:00 tomorrow.
- project_management: 012/019 new Front end Backlog task; 033/035 00000035 -> Completed; 034 00000249/272/296/280 -> Completed; 048 00000137 -> yuki; 054 00000267 + 00000214 -> Backlog; 072 00000162 -> olga; 073 00000122 -> nia; 078 00000066 -> kofi.

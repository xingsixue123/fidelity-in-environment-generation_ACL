# Interpretation decisions (verifier.py)

## General grading model
- PASS is decided only from the end state of the four mutable databases (calendar_events, crm_data, emails, project_tasks); this follows `pass_means` for all 60 tasks.
- The final text answer is not graded (it may be empty/None). Questions such as "can you check if I've met with X?" are judged by whether the right action was or wasn't taken.
- The trace is not graded. It is only used as (a) a fallback for analytics conditions if the pre-state's analytics dataset is not the known one, and (b) to trust environment-built subjects/bodies of `email.reply_email` / `email.forward_email` rows (see below).
- Intermediate mistakes that are undone before the end (e.g. assign to the wrong person, then fix it; no-op updates) are fine: only the end state counts.
- The required diff must be exact: requested deletions, requested field changes and requested new rows; any other deletion, field change or new row in these four tables → FAIL (e.g. "notify the participant" emails, extra events, duplicates).
- Duplicate actions (the same event/task/email created twice, or a forward sent twice to the same person) → FAIL.
- Changes to `plots_data` (analytics.create_plot) are allowed: they are harmless and don't touch any workplace record. `analytics_data` and `directory_emails` are read-only and ignored.
- The expected outcome is computed from the pre-state (who is "first meeting", which customers match, etc.); for the given pre-state this reproduces the reference outcome for every task.
- Post-state parsing accepts the pre-state layout (`seed` dict + `new` list), with deletions shown as a removed key or a `None` tombstone. Updates may be in place or shown as remove + re-add with the same id. Flat lists or dicts of rows are also accepted. Non-dict rows or missing tables → FAIL.
- A row that is removed and re-created with identical content (new id) counts as unchanged. A row that must be modified may also be removed and re-created with the requested change (e.g. delete + recreate a meeting at the new time). Content counts, not the id.
- Ids of newly created rows are never checked.

## Value comparison
- E-mail addresses: extracted from the field (display names allowed), compared case-insensitively. A field must hold exactly the expected address set.
- Enum values (status, list_name, board, product_interest): case/space/hyphen-insensitive ("Front End", "front-end", "Front end" are equal).
- Names (event_name, task_name, subjects): compared as case-insensitive alphanumeric token sequences, so punctuation, hyphens and quotes are ignored ("catch-up" = "Catch up", "Catch up soon?" = "Catch up soon").
- Datetimes and dates: parsed (seconds optional, "T" separator allowed) and compared exactly. Durations: compared numerically in minutes ("30" = "30.0" = 30).
- Unchanged-row comparison normalises whitespace, literal "\n" vs real newlines, HTML entities, and case in address/enum columns, so pure re-serialisation is not counted as a change.

## Time references (task clock: Thursday 2023-11-30 00:00:00)
- "last N days" / "past N days" = the N×24h before now: last 4 days covers 2023-11-26 00:00 onward, last 3 days 2023-11-27 onward. Items stamped later on 2023-11-30 also count (they are in the mailbox).
- "met with X in the last N days" = an event with X starting in [now−N days, now]. Meetings later today (after 00:00) have not happened yet.
- "longer than 10 days since I met X" = last event with X starting at or before now is more than 10 days ago (or none).
- "tomorrow" = Friday 2023-12-01. "Friday" (calendar/071, multi_domain/044) = 2023-12-01. "Tuesday" (calendar/078) = 2023-12-05; the previous Tuesday also has no qualifying meeting, so the outcome is the same either way.
- "next Friday" (task deadlines) = 2023-12-08, the Friday of next week; 2023-12-01 would be "tomorrow". Only 2023-12-08 is accepted.
- "last week" (email/049) = previous calendar week, Mon 2023-11-20 to Sun 2023-11-26.
- "first free slot from tomorrow" / "earliest time I'm free tomorrow" = earliest 30-minute gap on 2023-12-01 within 09:00–18:00 that doesn't overlap any existing event (from the pre-state). This is 13:00, and only that start time is accepted.
- Explicit times are taken literally even if they clash with existing events: Friday 3:30 = 15:30 (multi_domain/044); "at 12" on December 11 = 12:00 (multi_domain/020).
- "N weeks without response to a proposal" = status Proposal and last_contact_date on or before today − N weeks (6 weeks → ≤2023-10-19, 5 weeks → ≤2023-10-26).
- "overdue" = due_date strictly before today and list not Completed. A task due today is not overdue.
- "the latest/most recent/last email" = the maximum sent_datetime in the mailbox, even if stamped later on 2023-11-30 (email/069 → 00000206, email/086 → 00000188).

## Calendar
- calendar/001: delete the earliest-starting event on 2023-12-13 (00000256) only.
- calendar/016: rename the latest-starting event on 2023-12-08 (00000185) to "feedback discussion" (any case). No other field may change.
- calendar/021: the first Dec 4 event with yuki (00000062) gets start 2023-12-04 16:00 (+90 min). Duration and other fields stay unchanged.
- calendar/030/038/039: "next X meeting" = earliest event named exactly X (case-insensitive) starting at or after now. Only that one is deleted. "team evaluation" does not include "performance evaluation".
- calendar/093: "all future ones" = every "Health & Wellness Expo" event starting at or after now (only 00000082). Past ones must remain.
- calendar/060: sofia was met on 2023-11-27 (within 3 days), so the correct outcome is no change. If a meeting had been required, any event name would be accepted.
- calendar/064/069: no meeting with amir/carlos in the window, so exactly one 30-minute event "catch-up" with them at 2023-12-01 13:00 is required.
- calendar/071: "meetings on Friday before 12" = events on 2023-12-01 starting before 12:00 (00000165, 00000091). The 12:00 checkpoint stays.
- calendar/078: "after 3" = starting at or after 15:00. No such meeting exists, so the correct outcome is no change. Deleting a meeting that merely ends after 3 is a FAIL.

## CRM
- "leads" = customers with status Lead (it is a CRM status). crm/042 therefore has no matching customer: correct outcome is no change. crm/047 = the 3 Lena Services leads.
- crm/052: Nadia + Consulting + status Qualified or Proposal → only 00000027, reassigned to raj.
- crm/063: no Lena customer is Qualified + Hardware, so the correct outcome is no change.
- crm/071 and crm/077: no Software/Proposal customer was last contacted on or before 2023-10-19, so the correct outcome is no change. crm/078: exactly 00000058, 00000088, 00000132 and 00000195 → Lost.
- "move/give/reassign to <first name>" = set assigned_to_email to that person's directory address.
- On CRM rows that must be modified, appending to `notes` is tolerated (the original notes must be kept). Every other unrequested field change → FAIL.
- crm/019: the customer row must be deleted. Setting it to Lost is not deletion.

## Email
- Deletions (email/014, email/017): exactly the emails from that sender in the window: 014 → 00000066; 017 → 00000070 and 00000479. The 2023-11-24 email is outside the window.
- Dictated emails (email/028, multi_domain/051/071/096): exactly one new email to the right address. The subject must equal the dictated title (token-wise). The body must contain the dictated text (token-wise, punctuation/case/newline-insensitive); up to 30 extra tokens are allowed for a greeting or sign-off.
- Replies (email/037/082/086) are one new email to the original sender. The body must contain the given text, with ≤30 extra tokens (quoting the original body is also allowed). The subject must contain the original subject (e.g. "Re: …"), or the row must come from a successful `email.reply_email` on that email.
- Forwards (email/049/054/056/068/069/072): one new email per recipient. The subject must contain the original subject (e.g. "FW: …") and the body the full original body; a cover note is allowed. Both `forward_email` and a manual `send_email` count. If the trace shows a successful `email.forward_email` of that email to that person, either the subject or the body match is enough.
- email/072: one forward each to dmitri and yuki. A single email whose recipient field lists both addresses also counts.
- email/037: raj's (only) email about that subject (00000001). email/049: nia's 2023-11-21 email 00000308 → carlos. email/054 → 00000349; email/056 → 00000415; email/068 → 00000429; email/072 → 00000412.

## Multi-domain
- Analytics data is not in the state, so the branch outcomes are fixed from the known dataset (sha256 in pre-state), matching the reference: 096, 109, 120, 121 and 201 all take the "condition true" branch. With an unknown dataset, the branch comes from the analytics results in the trace; if none are available → FAIL.
- multi_domain/020: the 2023-10-19 email is from chenwei. Required: a 90-minute event "Update on Supply Chain Enhancement Workshop" with chenwei.zhang@atlas.com at 2023-12-11 12:00.
- multi_domain/044: no yuki email in the past 2 days, so a 30-minute "Catch up with yuki" with yuki on 2023-12-01 15:30 is required.
- multi_domain/051: fatima last met 2023-11-03 (the 2023-11-30 09:30 meeting is in the future), so the email is required. multi_domain/056: yuki was met 2023-11-22 (8 days), so the correct outcome is no change.
- multi_domain/071: kofi has overdue tasks, so only the "Overdue tasks" email is allowed; the "Good work" email → FAIL.
- multi_domain/084: olga is overdue, so a 30-minute "Catch up on overdue tasks" at 2023-12-01 13:00 is required. multi_domain/089: carlos's earliest open task is due today, so nothing is overdue and the correct outcome is no change.
- multi_domain/109: a 30-minute "Discuss engaged users" with nadia at 2023-12-01 13:00.
- multi_domain/120/121: the Backlog task "Improve average session duration" on the Front end board, due 2023-12-08, assigned to the person with the most Completed Front end tasks (nia, 6). Ties would accept any tied person.
- multi_domain/201: true branch only. Required: the task "Improve total visits" (kofi, Backlog, Front end, due 2023-12-08) plus a 30-minute "Discuss total visits" with kofi at 2023-12-01 13:00. Doing any else-branch action (email, CRM reassignment) → FAIL.

## Project management
- pm/012, pm/019: a new task with exactly the given name (any case), assignee, list Backlog, board Front end and due date. Repurposing an existing task is not creation and → FAIL.
- pm/033/035 (fatima: 00000035) and pm/034 (luis: 249, 272, 296, 280): every In Review task of that person → Completed, and nothing else.
- "currently working on / actively working on" = list In Progress only. pm/054 (jinsoo: 00000214, 00000267) → Backlog. pm/058: santiago has none, so the correct outcome is no change.
- pm/045: santiago has no In Progress task, so the correct outcome is no change. Reassigning In Review tasks instead → FAIL. pm/048: chenwei's In Progress 00000137 → yuki.
- "most urgent task" = open (not Completed) task with the earliest due date; ties would accept any one of them. pm/072 → 00000162 to olga; pm/073 → 00000122 to nia; pm/078 → 00000066 to kofi. Completed tasks with earlier due dates are not urgent.
- Only the assignee may change in the "reassign" tasks; moving the task to another list as well → FAIL.

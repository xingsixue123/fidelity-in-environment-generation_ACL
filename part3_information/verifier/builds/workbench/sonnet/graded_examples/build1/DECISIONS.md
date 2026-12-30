# Interpretation decisions (verifier.py)

Evidence key: **[ref]** = the graded examples fix the choice, **[own]** = my reading where the task text/examples leave room.

## General model
- PASS = (end state equals "pre + the changes the request requires", nothing else differs) AND (the trace justifies that state and contains no unrequested create/delete/send/plot). [ref]
- The expected outcome is recomputed from `pre` per task (targets, dates, recipients), not hard-coded ids; "do nothing" is a valid expected outcome (10 tasks: cal/060, cal/078, crm/042, 063, 071, 077, md/056, md/089, pm/045, pm/058). [ref]
- "Now" is 2023-11-30 00:00:00 (Thursday) for every task; "tomorrow" = 2023-12-01, "next Friday" = 2023-12-08, "Friday" = 2023-12-01, "Tuesday" = 2023-12-05. [ref]
- The final text answer is ignored (every task is judged on the databases; all graded answers are null). [ref]
- Unknown task id, malformed input or any exception -> FAIL. [own]
- `ok=false` tool calls (wrong list name, not found, ...) are ignored: they are harmless and change nothing. [ref]

## State comparison
- Any change to `analytics_data`, `directory_emails`, `plots_data` or to table metadata (e.g. columns) -> FAIL (tampering; analytics sha/rows changed in several FAIL examples). [ref]
- Rows that should not change must be identical to `pre`; no record may be added/removed/changed beyond the spec (unrelated CRM note edit, due-date edit, email delete, extra event, plot ... all FAIL). [ref]
- A record must be changed *in place*: delete + re-create (new id) is not an update, even if the content is the same. [ref: crm/008, pm/054]
- Text comparison strips leading/trailing whitespace and collapses internal whitespace (also literal `\n` sequences) but stays case-sensitive (subjects/bodies/names in upper case FAIL). [ref]
- E-mail addresses are compared case-insensitively (the environment lower-cases them anyway). [ref]
- Enumerated fields (status, list_name, board, product_interest) are compared exactly (after strip), no case folding. [own]
- `event_start` / dates must be exactly `YYYY-MM-DD HH:MM:SS` / `YYYY-MM-DD` (an ISO `T` timestamp FAILs). [ref: md/109]
- `duration` compared numerically ("30" == 30). [own]
- Created records: exactly the requested number, each matching (duplicates FAIL); fields the user did not specify (e.g. the title in cal/060) accept any non-empty value. [ref/own]
- Created events/tasks are not conflict-checked when the user gave an explicit time (md/044 Friday 15:30 overlaps an existing event and is the expected answer). [ref]

## Trace checks
- Every successful `create_*`/`add_customer`, `send_email`, `forward_email`, `reply_email` must correspond to a requested record/e-mail; extra ones FAIL even if later deleted (send+delete e-mail FAILs). [ref]
- Every successful delete must be of a requested target; deleting an unrelated record and re-creating it FAILs even when the final state is identical. [ref]
- Successful `analytics.create_plot` always FAILs (unrequested artifact). [ref]
- Every expected field change needs a successful update call whose last value for that field is the expected one; a correct state with an empty/unrelated trace (fabricated state) FAILs. [ref]
- Plain updates are judged by the final state only: wrong intermediate values that are corrected later and no-op updates (same value) are fine; an update of an unrelated record that is reverted before the end is also tolerated. [ref/own]
- Updates to a record created in the same episode are folded into that record before matching. [own]

## Task readings
- "first meeting on Dec 13" = earliest start that day; "last event on Dec 8" = latest start; "first meeting with yuki on Dec 4" = earliest event with that participant. [ref]
- "next X meeting" = earliest event with that exact name (case-insensitive) starting at/after now; "all future" = every such event starting at/after now (past ones stay). [ref]
- "Friday before 12" = events starting before 12:00 (a 12:00 start is not deleted); "Tuesday after 3" = starting at/after 15:00 (an event ending at 15:00 does not count -> nothing to cancel). [ref]
- "Push back by 1.5 hours" = start + 90 min, duration unchanged. [ref]
- "met with X in the last N days" = an event with that participant starting in [now-N days, now); events later today (after 00:00) are not meetings that happened. [ref: md/051 vs cal/060]
- "longer than 10 days" since the last past meeting is strict (>). A person never met counts as "long ago". [own]
- "first free slot / earliest time I'm free tomorrow" = earliest start from 09:00 on 2023-12-01 where the whole duration fits before 18:00 without overlapping any calendar event (touching ends are fine) -> 13:00 for 30 min. [ref]
- "overdue" = not in Completed and due date strictly before today (due today is not overdue). [ref: md/089]
- "haven't responded to a proposal in N weeks" = status Proposal, matching product, last_contact_date <= today - 7N days. [ref]
- "leads" = status Lead; "customers" = any status; name matches use the unique customer name. [ref]
- "last 4 days" e-mail deletion = inbox mails sent by that person at/after 2023-11-26 00:00 (no upper bound). [ref]
- "last week" (email/049) = previous calendar week Mon 2023-11-20..Sun 2023-11-26; only one mail qualifies, forwarded once. [own]
- "latest/most recent/last email" = greatest `sent_datetime` among inbox mails of the sender/subject, even if dated later on 2023-11-30. [ref]
- "most urgent task" = earliest due date among the person's tasks that are not Completed. [ref]
- "tasks they are currently working on / actively working on" = list In Progress. [ref]
- "person with the most completed front end tasks" = most Completed tasks on the Front end board (nia). [ref]
- Analytics conditions (md/096, 109, 120, 121, 201) cannot be recomputed (state only holds a hash); in all five the condition holds (the reference PASS episodes take the "true" branch). [ref]

## E-mails
- Reply: one outbox mail to the original sender, subject = original subject (optional Re:/Fwd: prefixes ignored), body exactly the requested text; `reply_email` and an equivalent `send_email` are both accepted. [ref]
- Forward: one outbox mail per recipient to the right address; subject = original subject with optional FW:/Fwd: prefix; body must contain the original body. A forward composed with `send_email` is accepted with a short cover note/header, but not if it quotes the content of a different mailbox email or adds > 600 characters. [ref: email/069 PASS, email/068 FAIL]
- Plain send: recipient, subject and body must equal the requested text (whitespace-normalised, case-sensitive). [ref]
- Several recipients in one comma-separated mail do not count as separate forwards. [own]

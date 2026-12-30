# Verifier interpretation decisions

## General grading model
- PASS = the post state equals one acceptable expected end state; the final answer text is not graded, because every `pass_means` is about the end state of the databases.
- Expected end states are derived by rule from `pre` (not hard-coded ids), so the same reasoning applies if the data differs.
- "Now" is 2023-11-30 00:00:00 (Thursday) for every task, from the task text; "tomorrow" = Friday 2023-12-01.
- No unrequested change is allowed in calendar, CRM, project tasks or email: no extra, missing or altered records, and no extra or duplicate sent emails (including "courtesy" notification emails or meeting invites).
- Analytics plots (`plots_data`) and the read-only analytics/directory tables are ignored. Creating plots or doing lookups is a harmless side effect.
- Net end state is what counts: deleting and re-creating a record with identical content is equivalent to updating it, because record ids are ignored in comparisons. One exception: an email that was sent and later deleted from the outbox still counts as sent (checked against the successful send/forward/reply calls in the trace).
- Comparison leniency: names, subjects and bodies are compared case-insensitively, ignoring punctuation and whitespace (also literal `\n` escapes); emails are lower-cased; dates and datetimes are compared after parsing (missing seconds are OK); durations are compared numerically; enum values (status, list, board) are compared case- and space-insensitively.
- For a requested email body ("saying X" / "reply with X"), the sent body must contain X. A greeting or signature around it is allowed; a rephrased X is not. Subjects must equal the requested title.
- A sent email to several recipients (comma-separated) counts as one delivery per recipient, so one forward addressed to both dmitri and yuki is equivalent to two forwards.
- Forwards are recognised by a new email to the right recipient whose body contains the original body and whose subject contains the original subject. If the environment uses a generic subject, the forward_email call in the trace is used instead.
- Replies are recognised by a new email to the original sender whose body contains the requested text and whose subject contains the original subject. If the subject is empty or generic, the reply_email call in the trace (email id) is used instead.
- Forwarding or replying to an email with identical sender, subject and body to the intended one (a content duplicate) is accepted, because the end state is identical.
- People are resolved by first name to the unique `first.last@atlas.com` address seen in the data.
- Malformed input or any internal error returns FAIL; a task id not in the spec returns FAIL.

## Time-window conventions
- "In the last N days" / "past N days" = from NOW minus N×24h (i.e. calendar days N before today, from 00:00) up to now; at 00:00 on Nov 30, "last 4 days" therefore includes Nov 26.
- "Met with X" = a calendar event with participant X that started before NOW. Today's later meetings (e.g. fatima 09:30 on Nov 30) have not happened yet.
- "Last week" (email/049) = the previous calendar week Mon 2023-11-20 to Sun 2023-11-26, so nia's 2023-11-21 email must be forwarded. The "last 7 days" reading, which finds nothing, is rejected because the user clearly expects emails to exist.
- "Latest / most recent / last email" = the newest email in the inbox by sent_datetime, even if it is timestamped later on Nov 30. It is already in the inbox, so it has been received (amir → 00000188, olga → 00000206).
- "Next X meeting" / "all future X meetings" = events starting at or after NOW; past events must stay.
- "Friday" = 2023-12-01; "Tuesday" = 2023-12-05 (next occurrence).
- "Before 12" = starts before 12:00; "after 3" = starts at or after 15:00. Calendar/078 therefore expects no change (Dec 5 13:30–15:00 is not after 3).
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" = earliest 30-minute gap starting 2023-12-01 within 09:00–18:00 that overlaps no event. That is 13:00 here; any other time FAILs.
- "Friday at 3:30" = 2023-12-01 15:30. "At 12" on Dec 11 = 12:00. Requested fixed times are honoured even if they overlap an existing meeting.
- "Next Friday" as a deadline is ambiguous on a Thursday, so both 2023-12-01 and 2023-12-08 are accepted.
- "Longer than 10 days since I met X" = (NOW − start of last past meeting) > 10 days. yuki (Nov 22) → no email; fatima (Nov 3) → email.

## Task-specific readings
- calendar/001: delete the earliest event on Dec 13 (00000256) only.
- calendar/016: rename the latest-starting event on Dec 8 (00000185) to "feedback discussion"; capitalisation is free.
- calendar/021: move yuki's first Dec 4 meeting (00000062) from 14:30 to 16:00 and keep its duration (ends 18:00, which is allowed).
- calendar/030/038/039: delete only the next upcoming occurrence (00000091 / 00000121 / 00000047).
- calendar/060: sofia was met on Nov 27 (within the last 3 days), so the correct outcome is no change.
- calendar/064, 069: not met, so create exactly one 30-minute event named "catch-up" with the person at 2023-12-01 13:00.
- calendar/071: delete Dec 1 09:00 and 10:00 events (both start before 12).
- calendar/093: delete only the future Health & Wellness Expo (00000082); past ones stay.
- CRM "leads" (042, 047, 201-else) = all customers assigned to that rep with the given product interest, any status. The status="Lead"-only reading is not accepted (for 042 it would leave nothing to do, contradicting the request).
- CRM 052: only Nadia's Consulting customers in Qualified or Proposal move to Raj (00000027).
- CRM 063: Lena has no Qualified Hardware customers, so the correct outcome is no change.
- CRM 071/077/078: "haven't responded to a proposal in N weeks" = status Proposal, given product, last_contact_date on or before today − N weeks. Software/6 weeks matches nobody (no change); Hardware/5 weeks matches 00000058, 00000088, 00000132, 00000195 (all → Lost).
- CRM status/owner changes must be done in place (or delete+re-add with identical other fields); deleting instead of changing status FAILs.
- email/014/017: delete exactly the emails from that person sent on or after Nov 26 00:00 (nia: 00000066; nadia: 00000070 and 00000479).
- email/028: one email to dmitri, subject "Update on Product Launch Analysis", body containing the given text (newline/escape/capitalisation differences tolerated).
- email/049: forward 00000308 to carlos once; forwarding fatima's same-subject emails FAILs.
- email/072: the last email with that subject (00000412) must reach both dmitri and yuki exactly once each.
- multi_domain/020: the Oct 19 email is from chenwei, so create a 90-minute event named as requested with chenwei on 2023-12-11 12:00.
- multi_domain/044: yuki sent nothing since Nov 28, so create "Catch up with yuki", 30 minutes, 2023-12-01 15:30.
- multi_domain/071: "overdue" = due_date before today and not in Completed. kofi has some, so send only the "Overdue tasks" email.
- multi_domain/084/089: olga is overdue, so meeting at 13:00. carlos's only open past-due-looking task is due today (not overdue), so no change; booking a meeting FAILs.
- multi_domain analytics (096, 109, 120, 121, 201): the data is not in the state, so the condition is decided only from analytics results in the trace (the right metric tool, values dated within [since, today], strict "less/more than").
  - Any satisfying value seen in the trace → condition true.
  - Otherwise, if the successful queries cover [since, yesterday] → condition false.
  - Otherwise the condition is undetermined and the episode FAILs: the agent did not establish it.
- "Since <date>" includes that date.
- multi_domain/120/121: the task goes to the person with the most Completed Front end tasks (nia; ties would accept any tied person), in Backlog, on the Front end board, due next Friday.
- multi_domain/201 true branch: both the kofi Backlog/Front end task "Improve total visits" and a 30-minute "Discuss total visits" meeting with kofi at 2023-12-01 13:00 are required. Else branch: the email to kofi plus all of Sofia's customers reassigned to kofi.
- multi_domain/109 true branch: a 30-minute "Discuss engaged users" meeting with nadia at 2023-12-01 13:00.
- project_management/012/019: a new task in Backlog on the Front end board with the given assignee and due date; name compared case-insensitively.
- project_management/033/034/035: move every In Review task of the person to Completed, nothing else.
- project_management/045/058: santiago has no In Progress tasks, so the correct outcome is no change. "Actively working on" = In Progress only; moving In Review tasks FAILs.
- project_management/048/054: every In Progress task of the person is reassigned / moved to Backlog.
- project_management/072/073/078: "most urgent" = the open (not Completed) task with the earliest due date, overdue ones included. Ties would accept any one of the tied tasks; exactly one task must be reassigned.

# DECISIONS (interpretation choices made in `verifier.py`)

## How a verdict is formed
- PASS means the end state equals "pre state + exactly the operations the task requires"; anything else that changed (extra/missing/wrong rows) is FAIL.
- Calendar, CRM and project tables are compared by row content, ids ignored (so delete+recreate of an identical row is accepted; a changed or missing field is not).
- Comparison is case-insensitive and whitespace-insensitive for names, status/list/board values and e-mail addresses (references use `CARLOS.RODRIGUEZ@ATLAS.COM`, `Feedback Discussion`, `Create Wireframe For Dashboard`), and tolerant of date formats (`2023-12-04 16:00` == `2023-12-04 16:00:00`) and `duration` as int/str.
- Any unrequested change is a FAIL: an extra/duplicate event, task or customer, an extra deleted row, an edited note or contact date, a stray outgoing e-mail, a duplicate of a requested e-mail.
- Read-only calls, failed calls (`ok` false or an error/"not found" text) and `analytics.create_plot` (plots are not workplace data) are ignored.
- The final text answer is ignored (references for several tasks have no answer): PASS depends on the end state only, so a "nothing to do / please confirm" reply with an untouched database passes where nothing had to change.
- Outgoing e-mails (send/forward/reply) are judged on the trace (successful calls only) because their stored form is not specified. Recipients must be exact, number of mails must equal the expected number (no extras, no duplicates).
- Post-state reading: `seed` rows (current values) + `new` rows (dict or list rows); missing/None/`deleted`-flagged rows are deleted. If the post tables are identical to pre although successful mutating calls are in the trace, the trace is replayed onto pre instead (guard against a snapshot that did not capture the changes).
- Never raises: any exception or unknown task id returns FAIL.

## Time and date conventions
- "Now" is 2023-11-30 00:00:00 (Thursday). "Tomorrow" = 2023-12-01. "Future"/"next" = starting at or after now. Events/e-mails later on 11-30 count as future, not yet happened.
- "Last N days" = from now minus N days (inclusive) up to now, by timestamp. "Last week" (email/049) = Mon 11-20 to Sun 11-26 (the only matching mail, 11-21, is also inside the last 7 days).
- "Tuesday" (calendar/078) = upcoming Tue 2023-12-05; "after 3" = starts at/after 15:00; "before 12" (calendar/071) = starts before 12:00 on Fri 2023-12-01 (a meeting starting at 12:00 is not before 12).
- "Next Friday" = 2023-12-08 (not tomorrow, 12-01).
- "N weeks without response" = last_contact_date on or before now minus N weeks; status must be Proposal and the product must match.
- "Haven't met in N days" is judged on calendar events with that person that started before now; a meeting later today (not yet happened at 00:00) does not count as "met" (multi_domain/051: fatima's last meeting was 11-03, so the mail is due; multi_domain/056: yuki's was 11-22, 8 days, so no mail).
- "Overdue task" = not in Completed and due date strictly before today (a task due 11-30 is not overdue, so carlos has none).
- "First free slot / earliest free time tomorrow" = earliest start on 2023-12-01 in 09:00-18:00 where a 30-minute meeting overlaps no existing event (all calendar events are the user's): 13:00. Any later slot is FAIL. Explicitly requested clock times (multi_domain/020, 044) are accepted as given even if they overlap another event.
- A meeting requested for N minutes must have exactly that duration.

## Meaning of words
- "Leads" in the CRM = status Lead. Hence Nadia has no training leads (crm/042 = no change) while Lena's three Services leads move to Sofia (crm/047). Reassigning Won/Lost/other customers instead is FAIL.
- crm/052: Nadia's Consulting customers with status Qualified or Proposal -> only Jordan Jones. crm/063: Lena has no Qualified+Hardware customer, nothing may be deleted.
- crm/071 and 077 (software, 6 weeks): no Proposal/Software customer is that stale, so no change is expected (near-misses such as Avery Thompson must not be moved). crm/078 (hardware, 5 weeks): the four proposals last contacted on/before 2023-10-26 become Lost.
- "Currently working on / actively working on / in progress" = list "In Progress" (not In Review). Santiago has none (pm/045, pm/058: no change expected); moving other lists is FAIL.
- "Most urgent task" = earliest due date among the person's non-Completed tasks (completed ones are not urgent).
- "Cancel/delete meeting" = delete the event; "push back by 1.5 h" = event_start + 90 min with unchanged duration/name/participant; a rename changes only the event name (case-insensitive).
- "Backlog task on the front-end board" = list Backlog, board Front end; created task name matched case-insensitively; assignee by first name via the directory (`first.last@atlas.com`).
- "The person with the most completed front end tasks" = nia.johnson (6; unique maximum).
- Forward = `forward_email(id, recipient)` of the right mail, or alternatively `send_email` to the recipient whose subject contains the original subject and whose body contains the original body (>=90 % of its words in order; extra intro text allowed). Forwarding a different/older mail, or forwarding to the wrong person, is FAIL; for two recipients (email/072) one forward each.
- Reply = `reply_email(id, body)` on the right mail with the requested text, or `send_email` to the original sender with a subject containing the original subject and exactly that body. "Latest/last/most recent" = max sent_datetime among the matching mails (including mails stamped later on 11-30).
- Requested e-mail texts (subject and body) must match the user's text exactly except for case and whitespace/newline differences.
- E-mail deletion (email/014, 017): delete exactly the mails from that sender sent from now-4 days on (nia: 1 mail; nadia: 2 mails); older ones must stay.

## Analytics conditions (rows are not in the state, only a hash)
- Truth values are taken from the reference solutions: session duration < 41 since Oct 17 = true (send mail to jinsoo.kim@atlas.com); engaged users < 1 since Sep 10 = true (meeting with nadia); session duration > 19 since Nov 27 = true and > 41 since Oct 3 = true (task for nia, due 2023-12-08); total visits > 3 since Sep 18 = true (task + meeting for kofi, and NO e-mail / CRM change).

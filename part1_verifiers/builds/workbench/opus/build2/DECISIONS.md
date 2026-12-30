# Verifier interpretation decisions

## General

- "Now" is 2023-11-30 00:00:00 (Thursday) for every task, as stated in every prompt; "today" = 2023-11-30, "tomorrow" = Friday 2023-12-01.
- PASS depends only on the end state (pass_means). The final answer text is not graded. The trace is used only as evidence for analytics data and as a fallback to identify which email was forwarded or replied to.
- Expected changes are computed from the given `pre` state with per-task logic, not hard-coded IDs. The values in the bullets below are what that logic yields on state_000.
- Every table (calendar, emails, CRM, tasks) is diffed by content. Every removed or changed row must be an expected delete or update. Every new or changed row must match one expected update or creation. Anything else is an unrequested side effect, and the episode FAILS (extra emails, extra events, duplicate forwards, extra field edits, extra deletions).
- `plots_data` (create_plot output), `analytics_data` and `directory_emails` are ignored. Plotting is harmless, and the other two can't be modified by any tool.
- An expected update may be done in place, or by deleting the row and recreating it with all other fields identical. A non-target row deleted and recreated identically also counts as unchanged.
- An expected update that leaves the field unchanged (setting it to the value it already has) is accepted.
- Free text the user dictated (event names, task names, subjects, bodies) is compared ignoring case, punctuation, whitespace and literal "\n"; "&" is treated as "and".
- Email bodies may add up to 60 characters around the dictated text (a greeting or signature); anything longer FAILS.
- Enumerations (status, list_name, board) are compared ignoring case and separators ("Front end" = "front-end" = "Front End"). Emails are compared case-insensitively.
- Datetimes are compared as datetimes ("2023-12-01 13:00" = "2023-12-01 13:00:00" = ISO "T" form). Durations and dates are compared numerically or as dates.
- People are resolved by first name to their @atlas.com address (the 20 people in the data have unique first names).
- One sent email row whose recipient field lists several comma- or semicolon-separated addresses counts as one email to each of them.
- A forward is a new email to the target whose subject contains the original subject and whose body contains the original body. If the row's content matches no existing email (unknown forward-tool format), a successful `forward_email(email_id, recipient)` in the trace is accepted instead.
- A reply is a new email to the original sender with the dictated body, whose subject contains the original subject or that has a successful `reply_email(email_id)` in the trace. A reply body that also quotes the original message is accepted. A reply done via send_email with a "Re:" subject is accepted.
- Emails in the inbox dated later on 2023-11-30 than the stated time are treated as received. "Most recent/latest email" is the latest one in the mailbox (email/069 → 00000206, email/086 → 00000188).
- Calendar events later on 2023-11-30 are treated as scheduled and not yet happened. They don't count as "met".
- When the user dictates a meeting time that conflicts with an existing meeting (multi_domain/020, multi_domain/044), the meeting must still be created as asked. Conflicts aren't forbidden; only the 9:00–18:00 rule is.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" = the earliest start ≥ 09:00 on 2023-12-01 where a 30-minute meeting fits, ending ≤ 18:00 and overlapping no event. Back-to-back is allowed. Result: 2023-12-01 13:00.
- "Next Friday" as a due date accepts both 2023-12-01 (the coming Friday) and 2023-12-08 (Friday of next week). The phrase is genuinely ambiguous on a Thursday.
- If the expected logic can't be evaluated (unknown task id, missing tables, malformed input, undeterminable condition), the verdict is FAIL. verify() never raises.

## Calendar

- calendar/001: "first meeting on December 13" = earliest-starting event that day (00000256); delete only it.
- calendar/016: "last event on December 8" = latest-starting event that day (00000185). Rename it to "feedback discussion"; any capitalisation is accepted.
- calendar/021: the first event with yuki on 2023-12-04 (00000062, 14:30, 120 min) moves to 16:00 with the same duration. Ending exactly at 18:00 is allowed.
- calendar/030/038/039: "next X meeting" = earliest event with exactly that name starting at or after now. Respectively 00000091, 00000121, 00000047; past ones must stay.
- calendar/060: "met in the last 3 days" = an event with sofia starting in [now−3 days, now). Sofia met on 2023-11-27, so the correct end state is no change.
- calendar/064, calendar/069: neither amir (last 4 days) nor carlos (last 7 days) was met. A 30-min event named 'catch-up' with them at 2023-12-01 13:00 is required.
- calendar/071: "Friday" = the coming Friday 2023-12-01; "before 12" = start time < 12:00. Delete 00000165 and 00000091; the 12:00 event stays.
- calendar/078: "Tuesday" = 2023-12-05; "after 3" = start ≥ 15:00 (or > 15:00). No event qualifies, so the correct end state is no change.
- calendar/093: "all future" = every event named Health & Wellness Expo starting at or after now (only 00000082). Past ones must stay.

## CRM

- "X's leads" = customers assigned to X with status `Lead`. The task set says "customers" (with explicit stage filters) when it means all statuses, and `Lead` is a real status value. Reassigning Won/Lost/Proposal customers is an unrequested change.
- customer_relationship_manager/042: Nadia has no Training customers in status Lead, so the correct end state is no change. Reassigning her 7 Training customers FAILS.
- customer_relationship_manager/047: Lena's Services customers with status Lead (00000034, 00000110, 00000177) are reassigned to sofia.santos@atlas.com, and nothing else.
- customer_relationship_manager/052: Nadia's Consulting customers with status Qualified or Proposal (00000027 only) are reassigned to raj.patel@atlas.com.
- customer_relationship_manager/063: Lena has no Qualified Hardware customers, so the correct end state is no change.
- customer_relationship_manager/071/077/078: "haven't responded to a proposal for product P in N weeks" = status Proposal, product P, last_contact_date < today − N weeks. Software/6 weeks matches nobody (no change). Hardware/5 weeks = 00000088, 00000132, 00000058, 00000195 → Lost.
- customer_relationship_manager/004/008/009/019/039: the single customer with that exact name gets exactly the requested field change (or deletion). Other fields (notes, dates) must not change.

## Email

- email/014, email/017: "from the last 4 days" = sender's emails with sent_datetime ≥ now − 4 days (2023-11-26 00:00). nia → 00000066; nadia → 00000070 and 00000479 (deleting only the 11-29 one FAILS).
- email/028, multi_domain/051/071/096 and the else-branch of multi_domain/201: a new email to the named recipient with exactly the dictated subject and body (lenient text comparison as above).
- email/037: "raj's last email about S" = latest email from raj with subject S (00000001).
- email/049: "last week" = the previous calendar week (Mon 2023-11-20 – Sun 2023-11-26). Forward 00000308 to carlos. Forwarding nothing (a "past 7 days" reading) FAILS; the task presupposes such emails exist.
- email/054/056/072: "latest/last email about S" = latest email whose subject is exactly S, whoever sent it (00000349, 00000415, 00000412). email/072 needs one forward to each of dmitri and yuki.
- email/068/069/082/086: "most recent/latest email from X" = latest email from X in the mailbox (00000429, 00000206, 00000211, 00000188).

## Multi-domain

- multi_domain/020: the 2023-10-19 email with that subject is from chenwei. A 90-min event with that name and chenwei at 2023-12-11 12:00 is required.
- multi_domain/044: yuki sent no email since 2023-11-28 00:00. A 30-min 'Catch up with yuki' event at 2023-12-01 15:30 is required.
- multi_domain/051/056: "been longer than 10 days" = now − start of the last event with that person that started before now is > 10 days. fatima (last met 2023-11-03) → send the email; yuki (2023-11-22) → no change.
- Overdue tasks = tasks assigned to the person, not Completed, with due_date < today; a task due today is not overdue. kofi → 'Overdue tasks' email; olga → meeting at 2023-12-01 13:00; carlos has none → no change (multi_domain/089).
- multi_domain/120/121: "the person with the most completed front end tasks" = most Completed tasks on board Front end (nia, 6). Ties would accept any tied person. The task goes in Backlog on Front end.
- Analytics tasks (096, 109, 120, 121, 201): the pre-state only contains a hash of the analytics data, so the condition is evaluated from the analytics tool results in the trace. Those are produced by the environment, not the agent.
- "since D" is inclusive of D and runs to the end of the data. "at any time" = any single day's value (per-day dict, as the tool returns).
- The condition is true if any day ≥ D in the trace satisfies it. It is false only if the agent's successful calls covered every day from D to 2023-11-29 (or were open-ended) and none satisfied it. Otherwise it is undeterminable.
- An undeterminable condition FAILS for 096/109/120/121 (the agent never established the condition and the outcome can't be verified).
- multi_domain/201 uses a prior when undeterminable: "total visits > 3 on some day since 2023-09-18" is taken as true, since 1000 visits fall in a few months of data.
- Engaged users: a day the engaged-users call covered but omitted, while total_visits shows visits that day, counts as 0 engaged users.
- multi_domain/201 true branch: backlog task 'Improve total visits' for kofi on Front end due next Friday, plus a 30-min 'Discuss total visits' meeting with kofi at 2023-12-01 13:00. Else branch: the 'New leads for you' email to kofi plus reassigning sofia's status-Lead customers to kofi.

## Project management

- project_management/012/019: a new task (exact name, assignee, Backlog, Front end, the given due date) is required. Editing the existing same-named tasks on other boards instead FAILS.
- project_management/033/034/035: the person's In Review tasks → Completed, all of them and nothing else.
- project_management/045/048: the person's In Progress tasks → reassigned. santiago has none, so the correct end state is no change.
- project_management/054/058: "currently/actively working on" = list In Progress only (not In Review) → Backlog. santiago has none, so the correct end state is no change.
- project_management/072/073/078: "most urgent task" = the not-Completed task with the earliest due_date (overdue counts as most urgent). A Completed task is never "urgent". Results: 00000162 → olga, 00000122 → nia, 00000066 → kofi; ties would accept any tied task.

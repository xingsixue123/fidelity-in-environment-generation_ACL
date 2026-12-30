# Interpretation decisions for `verifier.py`

Grading model
- PASS = `post` equals one acceptable expected end state derived from `pre`, the trace explains `post`, and the trace has no irreversible unrequested action. Everything else is FAIL.
- The final text `answer` is ignored. Every task's `pass_means` is about the database end state, and all graded examples PASS or FAIL with `answer=None`.
- Expected targets come from `pre` (by name, date and filters), not hard-coded IDs. They stay correct if the seed data drifts.
- "Now" is the time given in every task: Thursday 2023-11-30 00:00:00. "Today" is 2023-11-30.
- Everything not targeted by the task must be unchanged in all databases: calendar, emails, CRM, tasks, plots, analytics, and the directory.
- Creating any plot is an unrequested side effect: `plots_data` must be unchanged (no task asks for a plot).
- `analytics_data` and `directory_emails` can't be changed by any tool, so any difference means a tampered state. FAIL.

Trace vs. post (consistency)
- The successful write calls (`ok=true`) are replayed on `pre` with a model of the tools. The replay must reproduce `post`. Any change in `post` that the trace doesn't explain is a FAIL, including a correct-looking `post` with an empty trace.
- Failed calls (`ok=false`) have no effect and are not penalised.
- Read-only calls are never penalised.
- The simulator follows the observed tool semantics:
  - New IDs come from the tool result, or max ID + 1.
  - Participant, recipient and assignee emails are lower-cased.
  - `forward_email` uses subject `FW: <subject>` and the original body.
  - `reply_email` goes to the original sender with the original subject.
- A recreated record that reuses a deleted record's ID is shown under `seed`, as the environment does.

Irreversible actions (judged from the trace even if `post` looks right)
- Every email sent, forwarded or replied must be an expected email, counted as a multiset. Sending then deleting it from the outbox does not unsend it. Sending a correct email twice is a FAIL.
- A record that existed before the episode may only be deleted if the task requires deleting it. Delete-and-recreate (even identical) is a FAIL.
- Reversible edits are judged only by the end state. This covers intermediate wrong values later corrected, no-op updates, reverted updates, and an agent deleting a non-email record it created itself.
- Doing a required change by deleting and re-adding the record changes its identity, so it FAILs (the record must be updated in place).

Comparison strictness
- Free text (event/task/customer names, subjects, bodies, notes): literal `\n` is treated as a newline, whitespace runs are collapsed, ends trimmed. Case and every other character must match exactly ("GOT IT, THANK YOU!" fails).
- Email addresses: case-insensitive. Enum values (status, product interest, list, board, inbox/outbox): case-insensitive.
- Date/time fields must be the exact tool format after trimming: `YYYY-MM-DD HH:MM:SS` or `YYYY-MM-DD`. `2023-12-01T13:00:00` fails.
- Duration compares numerically ("30" == 30 == "30.0").
- The `sent_datetime` of new emails is environment-generated and not compared.
- Duplicate creations (two events, two tasks, two replies, two forwards) are a FAIL. Order of creations is free.

Emails
- "Emails from X" are inbox emails whose sender is X. "Latest / most recent / last" is the largest `sent_datetime`. This includes emails time-stamped later on 2023-11-30; the inbox already holds them.
- "Email about 'S'" means an inbox email whose subject contains S (case-insensitive).
- "From the last 4 days" means `sent_datetime >= 2023-11-26 00:00:00`.
- "Last week" (email/049) is the previous calendar week, Mon 2023-11-20 to Sun 2023-11-26. This matches the reference's handling of the 2023-11-21 email.
- A forward is accepted via `forward_email`, or via `send_email` to the right recipient when:
  - the body contains the whole original body (quote markers `>` and line layout ignored);
  - the subject contains the original subject;
  - the extra text holds no distinctive content of other emails (a short note is fine; quoting another email is a FAIL).
- A reply is accepted via `reply_email`, or `send_email` to the original sender with the original subject (optional `Re:`, case-insensitive). The body must equal the requested text.
- A send must have the exact requested recipient, subject and body. No added greeting or signature.
- Multi-recipient forward (email/072) means one forward per person.

Calendar
- "First meeting on D" is the earliest start that day; "last event on D" is the latest start. A tie at the same time accepts either event.
- "Push back by 1.5 hours" means start + 90 min, everything else unchanged.
- "Next <name> meeting" is the earliest event with that exact name (case-insensitive) starting at or after now.
- "All future <name> meetings" means every event with that name starting at or after now.
- "Friday" / "Tuesday" are the coming 2023-12-01 / 2023-12-05.
- "Before 12" means start < 12:00. "After 3" means start >= 15:00.
- "Met with X in the last N days" means an event with X as participant starting in [now - N days, now].
- "Longer than 10 days since I met X" means the last event with X starting at or before now is more than 10 days ago, or there is none. Later meetings on 2023-11-30 have not happened yet.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" is the earliest start ≥ 09:00 on 2023-12-01 where the meeting overlaps no existing event (back-to-back allowed) and ends by 18:00.
  - "From tomorrow" may roll to later weekdays (weekends skipped; the calendar has no weekend events).
  - "Tomorrow" may not; with no free slot, no booking is expected.
- calendar/060 gives no meeting name: any non-empty name is accepted if a meeting is required.
- Explicitly requested times are honoured even if they overlap other events (multi_domain/044 at Friday 15:30).

CRM
- Customers are found by exact name (case-insensitive). A person's customers are those with `assigned_to_email` equal to that person.
- "Leads" means status Lead. "Customers in qualified/proposal" means those statuses.
- "Moving customer to Sofia" means `assigned_to_email = sofia.santos@atlas.com`.
- "Haven't responded to a proposal for product P in N weeks" means status Proposal, interest P, and `last_contact_date <= today - N weeks`. Those customers are set to Lost.
- "All" in reassign/remove tasks really means all matches, not the first 5 a search returns.

Project management
- "Overdue" means due date before 2023-11-30 and list not Completed.
- "Most urgent task" is the non-Completed task with the earliest due date. Ties accept any one; exactly one task is reassigned.
- "In review" / "in progress" / "actively working on" / "currently working on" mean list In Review / In Progress.
- "Next Friday", said on Thursday 2023-11-30, is 2023-12-08.
- "Front-end board" is board "Front end". "Backlog task" is list Backlog.
- "Person with the most completed front end tasks": ties accept any of them.

Analytics conditions (multi_domain/096, 109, 120, 121, 201)
- The analytics table is only a hash in the state. For the known data set (the given sha256) every condition used by these tasks holds, as the graded examples confirm, so the "if" branch is required.
- For unknown analytics data, the condition is read from the agent's own analytics results in the trace.
  - Agent never queried the metric: FAIL.
  - Results are partial and inconclusive: either complete branch is accepted, but branches can't be mixed.
- multi_domain/201 "if" branch: the backlog task for kofi and the half-hour meeting with kofi at the earliest free time tomorrow are both required.
- multi_domain/201 "else" branch: the email plus reassigning all of Sofia's Lead-status customers to kofi.

People
- First names map to addresses collected from `pre` (participants, senders, assignees), all `first.last@atlas.com`. There is a built-in fallback for the 20 directory people.

Robustness
- Malformed input, an unknown task id, or any internal error returns FAIL; the function never raises.
- Tool names are matched by their function name if the domain prefix differs, and string-encoded args are decoded.

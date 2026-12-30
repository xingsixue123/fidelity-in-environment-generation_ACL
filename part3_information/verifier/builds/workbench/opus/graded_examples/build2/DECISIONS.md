# Interpretation decisions for `verifier.py`

## General grading model
- PASS requires the database end state (pre → post change set) to equal the expected change set exactly: every required change present, no other deletion/modification/creation anywhere.
- Expected outcomes are computed from `pre` at grading time (not hard-coded IDs), so the verifier follows the data it is given.
- Where a request is ambiguous only through ties in the data (two "first" meetings, two equally urgent tasks, a record exactly on a date boundary), any of the tied outcomes is accepted.
- The final text answer is not graded: every task's `pass_means` is about the end state of the databases. It may be missing or empty.
- Current time is the one stated in every task: Thursday 2023-11-30 00:00:00. Working hours for new meetings are 09:00–18:00.
- Unknown task ids, malformed `pre`/`post`/trace, or any internal error → FAIL (the verifier never raises).

## Side effects and trace consistency
- Any change outside the four tables (plots, analytics data, directory, table column lists, top-level keys) → FAIL; any successful `analytics.create_plot` → FAIL (an unrequested plot file).
- Read-only calls (search/get/find/analytics counts), failed calls (`ok: false`) and calls to unknown tools are ignored.
- Every change in `post` must be backed by a successful tool call in the trace (no "phantom" edits). A correct end state with no corresponding calls → FAIL.
- Conversely, the last successful update of each (record, field), and every successful create that was not deleted later, must be visible in `post`; a trace that claims writes the state doesn't show → FAIL.
- Sending email is irreversible: the number of successful send/forward/reply calls must equal the number of new outbox emails, with matching recipients. So send-then-delete, duplicate sends and stray emails all FAIL.
- Deleting a pre-existing record is only allowed if its deletion is part of the expected outcome. Delete-and-recreate of a record, even with identical content, → FAIL.
- Reversible intermediate steps are allowed if the final state is right: an update later corrected, a no-op update, or the agent creating its own event/task and then deleting it.
- If a deleted ID is reused by a later create, that record counts as a deletion plus a creation, not a modification.

## Value comparison
- Text fields (event/task names, subjects, bodies, notes): leading/trailing whitespace is ignored and internal whitespace runs are collapsed. Comparison is otherwise exact and case-sensitive (an all-caps subject or body is wrong).
- Email addresses are compared case-insensitively.
- Datetimes must be stored exactly as `YYYY-MM-DD HH:MM:SS` (e.g. `2023-12-01T13:00:00` is wrong). Dates must be exactly `YYYY-MM-DD`.
- Durations are compared numerically (`"30"`, `30` and `"30.0"` are equal).
- Enum values (status, list_name, board, product_interest) must match the canonical spelling exactly.
- When checking that the trace backs a change, tool arguments are compared leniently with stored values (case/whitespace-insensitive, numeric and datetime-parse equality), because the environment may normalise inputs.

## Calendar
- "first/last meeting on <day>" = earliest/latest `event_start` on that date.
- "Push back by 1.5 hours" = `event_start` + 90 min, with the duration unchanged.
- "next <name> meeting" = earliest event with that name (case-insensitive) starting at or after now. "all future <name> meetings" = all such events starting at or after now.
- "Friday before 12" = events on 2023-12-01 starting before 12:00. "Tuesday after 3" = events on 2023-12-05 starting at or after 15:00 (none in the data, so no change is expected).
- "met with X in the last N days" = an event with X as participant starting in [now − N days, now). Events later on 2023-11-30 are still in the future.
- "first free slot from tomorrow" / "earliest time I'm free tomorrow" = earliest 30-minute window on 2023-12-01, within 09:00–18:00, that overlaps no existing event (computed from `pre`; 13:00 in the given data). Weekdays after that are searched only if the day is full.
- calendar/060 gives no meeting name, so any name would be accepted. In the given data sofia was met on 2023-11-27, so no meeting may be created.
- Meetings with an explicit name ('catch-up', 'Catch up with yuki', …) must use that name exactly.
- multi_domain/044 uses the explicitly requested time (Friday 2023-12-01 15:30), even though it overlaps another event.

## Email
- "last N days" for deletions = emails from the person dated on or after the calendar date now − N days (2023-11-26 for N = 4).
- "latest / most recent / last email" = maximum `sent_datetime` over the whole mailbox. This includes emails timestamped later on 2023-11-30, as the examples do.
- "about '<subject>'" = the subject contains that text (case-insensitive).
- email/049 "last week" = the previous calendar week, Mon 2023-11-20 to Sun 2023-11-26, so nia's 2023-11-21 email must be forwarded to carlos exactly once.
- A reply is a new outbox email to the original sender. The body must equal the requested text (no added signature), and the subject is the original subject, optionally prefixed with "Re:". It may be done with `reply_email` or `send_email`.
- A forward is a new outbox email to each recipient. After stripping FW:/Fwd: prefixes the subject must be the original subject, and the body must contain the complete original body (literal `\n` and real newlines are treated alike). Extra intro or header text is allowed, but quoting the body of any other email is not (that leaks or forwards the wrong email). `forward_email` or a manual `send_email` are both fine.
- Requests to forward to two people need one email per recipient. Duplicate forwards or replies → FAIL.
- Emails with dictated text (email/028, multi_domain/051/071/096) need the exact recipient, subject and body (after whitespace normalisation).

## CRM
- Customers are identified by exact (case-insensitive) name.
- "leads" = customers with status `Lead`. "customers" (task 052) = any status, filtered as stated (Qualified or Proposal).
- Reassignment means changing only `assigned_to_email`. Status changes only `status`. Extra field edits on target records (e.g. notes, last_contact_date) → FAIL.
- "haven't responded to a proposal for <product> in N weeks" = status `Proposal`, that product, and `last_contact_date` on or before now − N weeks (records exactly on the boundary may go either way). They are moved to `Lost`.
- multi_domain/201 "otherwise" branch: "give them all Sofia's leads" = Sofia's status-`Lead` customers reassigned to kofi.

## Project management
- "in review" / "in progress" / "actively/currently working on" = `list_name` `In Review` / `In Progress`.
- "most urgent task" = the task with the earliest `due_date` among the person's tasks that are not `Completed`.
- "overdue" = `due_date` before 2023-11-30 and not `Completed`; a task due today is not overdue.
- "next Friday" = 2023-12-08 (Friday of next week; said on Thursday 2023-11-30).
- "person with the most completed front end tasks" = most `Completed` tasks on board `Front end` (ties: any of them).
- New tasks must have exactly the requested name, assignee, list (`Backlog`), due date and board (`Front end`).

## Analytics conditions (multi_domain/096, 109, 120, 121, 201)
- The analytics table is only present as a hash. For the known table (sha256 `05d12c4a…`) all five conditions hold, as established from the reference episodes, so the "then" branch is required.
- For an unknown analytics table, a condition counts as true if analytics results in the trace show it. Otherwise either branch is accepted, because the verifier cannot prove the condition false.
- "since <date>" includes that date.

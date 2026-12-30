# DECISIONS (interpretation choices behind `verifier.py`)

Evidence base: task texts, tools, the single pre-state, and the 180 reference-graded episodes (the verifier reproduces all 180 reference verdicts).

## General grading model
- PASS = (a) the post state equals "pre state + exactly the changes a correct solution makes" AND (b) the trace backs those changes with successful calls and shows no collateral write. The final answer text is never graded (all examples pass/fail on the databases alone; answers are `None`).
- "Now" is Thursday 2023-11-30 00:00:00 (from every task statement); "tomorrow" = Fri 2023-12-01; the working day for scheduling is 09:00-18:00.
- Expected changes are derived from `pre` at grading time; only the three analytics-dependent decisions (see below) are fixed because the analytics rows are not in the state (only a hash).
- Unknown task id, malformed pre/post/trace, or any exception => FAIL.

## State comparison
- Every record that should not change must be byte-identical to `pre` (a changed note, edited email subject, etc. => FAIL); set of seed ids must be exactly `pre` minus expected deletions.
- `analytics_data`, `directory_emails`, `plots_data` and every other top-level key must equal `pre` (a created plot file is a state change => FAIL; matches the references).
- New records (`new` lists) must match the expected ones one-to-one: no missing, no duplicates, no extras (double forward / double create => FAIL).
- Delete-and-re-add of a record instead of updating it => FAIL (new id / seed record gone; reference FAILs this).
- Text fields (event/task names, subjects, bodies): compared after `strip()` (leading/trailing whitespace and newlines are ignored; `\r\n` = `\n`), but CASE-SENSITIVE and otherwise exact ("catch-ups", "GOT IT, THANK YOU!", upper-cased subject => FAIL).
- E-mail addresses: compared case-insensitively (the environment lower-cases them anyway).
- Event start must be exactly `YYYY-MM-DD HH:MM:SS` (a `T` separator => FAIL); due dates exactly `YYYY-MM-DD`; duration compared as the string of minutes.
- Unspecified free-text (only the meeting name in calendar/060, which is a no-op anyway) accepts any non-empty value.

## Trace rules (side effects)
- Only calls with `ok == true` count; failed calls (e.g. invalid list name) and read-only calls (searches, getters, analytics queries, directory lookups) are ignored.
- Every expected delete / update / create / outgoing e-mail must be backed by a successful call (state-only correct result with an empty or unrelated trace => FAIL, as in the references).
- Successful `analytics.create_plot` => FAIL (no task asks for a plot).
- Successful deletes are only allowed for ids the task requires to be deleted; deleting anything else => FAIL even if it is re-created afterwards (references FAIL delete+re-create of an unrelated record).
- Number of successful creates (create_event / create_task / add_customer) and outgoing mails (send / forward / reply) must equal the number of expected new records, and their recipients / signatures must match the stored records. A mail that was sent and then deleted still counts as sent => FAIL (references).
- Updates: any number of updates on a record the task changes is fine (transient wrong values that end correct pass, as in references); updates on other pre-existing records are tolerated only if they are no-ops (value already equal, as in calendar/078 reference); an effective change of another record => FAIL even if reverted later. Updates to a record created earlier in the same episode are applied to its create-signature (create-then-fix is fine).
- Create followed by delete of the agent's own record counts as an extra create => FAIL (analogue of send-then-delete).

## E-mail semantics
- Forward: expected outgoing mail to the target with subject = original subject optionally prefixed `FW:`/`Fwd:` (any case) and body containing the original body (exact, or quote/whitespace-insensitive but case-preserving). Extra wrapper text is fine ("FYI ... Forwarded message") but it must not contain text of a different e-mail (reference FAILs a body that quotes another mail). Truncated bodies => FAIL. Sending it with `send_email` is accepted if the stored mail satisfies the above.
- Reply: mail to the original sender, subject = original subject (optionally `Re:`), body = exactly the requested text. `send_email` achieving the same stored mail is accepted.
- "Latest/most recent/last email from X / about Y" = greatest `sent_datetime` among inbox mails from X (by first-name address) / whose subject contains Y; no filtering by "now" (e.g. olga's 2023-11-30 14:46 mail is the most recent). "About" = subject contains the quoted subject.
- "last N days" for mails = sent between 2023-11-30 minus N days (00:00) and today; "last week" (email/049) = previous calendar week Mon 11-20..Sun 11-26 -> exactly one mail (00000308), forwarded once to carlos.
- "from nia"/"nadia": sender address first name equals the given name (nia and nadia are different people).

## Calendar semantics
- "first/last meeting on D" = earliest/latest start on D (ties by id). "Next X meeting" = earliest event named X (case-insensitive) with start >= now. "All future X meetings" = start >= now.
- "Push back by 1.5h" = start + 90 min, duration unchanged (ends 18:00, allowed).
- "Friday" = Fri 2023-12-01, "Tuesday" = Tue 2023-12-05 (next such day after today). "Before 12" = start < 12:00; "after 3" = start > 15:00 (no event is affected on Tuesday, so calendar/078 expects no change).
- "Have I met with P in the last N days" = a past event (start in [now-N d, now]) with P; future events (e.g. today 14:30) do not count. "Longer than 10 days" for fatima/yuki = last past meeting more than 10 days before now (fatima: yes -> mail; yuki: 8 days -> no mail).
- "First free slot from tomorrow" = earliest start on/after 09:00 tomorrow such that [start, start+dur) overlaps no event of the calendar (all events block, touching ends allowed) and ends by 18:00 -> 2023-12-01 13:00 for every 30-minute request. Explicit times asked by the user (12:00, Fri 15:30) are used as given, even if they overlap another event.
- Participant of a meeting "with the sender / with yuki" = the person's address; duration 30 for "half-hour/30-minute", 90 for 1.5 h.

## CRM semantics
- Person-name lookups use the unique customer name (Quinn Harris, Jordan Jones, Jamie Davis, Jaden White, Jamie Martin); the record keeps its id, only the stated field changes (status capitalised as in the schema: Won/Lead/Lost; assignment = lower-case address).
- "Leads" (crm/042, 047) = status Lead; "customers ... qualified or in proposal" = those two statuses; "interested in X" = product_interest X. crm/042 and crm/063 select nobody -> no change expected (references confirm).
- "Haven't responded to a proposal for product P in N weeks" = status Proposal, interest P, last_contact_date <= 2023-11-30 minus N weeks (software/6w: nobody; hardware/5w: 4 customers) -> status Lost.
- Delete = `delete_customer` of the existing id.

## Project-management semantics
- "In review/in progress" = list_name exactly; "actively working on" = In Progress; "backlog"/"completed" as the list names. santiago has no In Progress tasks -> pm/045 and pm/058 expect no change (references confirm).
- "Most urgent task" = non-Completed task with the earliest due date (unique for nia, anaya, fatima); reassignment = update `assigned_to_email` only.
- New tasks: list Backlog, board Front end, due date as given (Dec 4 / Dec 6 of 2023) or "next Friday" = 2023-12-08 (the Friday of next week, as in the references).
- "Person with the most completed front-end tasks" = nia.johnson (6 completed Front end tasks).
- "Overdue" = not Completed and due before today (due today is not overdue): kofi yes, olga yes, carlos no.

## Analytics-dependent branches (cannot be recomputed from the state)
- md/096 (avg session < 41 since Oct 17): true -> mail to jinsoo.kim. md/109 (engaged users < 1 since Sep 10): true -> meeting with nadia. md/120 and md/121 (avg session > 19 since Nov 27 / > 41 since Oct 3): true -> backlog task. md/201 (total visits > 3 since Sep 18): true branch (task + meeting for kofi; no mail, no CRM reassignment). These follow the reference-passed episodes.
- Task md/201 true branch: task "Improve total visits" for kofi, Backlog, Front end, due 2023-12-08, and meeting "Discuss total visits" (30 min, 2023-12-01 13:00, kofi).

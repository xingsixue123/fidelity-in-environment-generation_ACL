# DECISIONS (interpretation choices behind `verifier.py`)

"Owner Qn" = the environment owner's answer to question n; those were followed exactly. Everything else is my reading.
Reference time is 2023-11-30 00:00:00 (Thursday); `pre` is always the seed, expectations are computed from it.

## Method
- Verdict = end state only (+ three trace checks). Expected end state = seed + the task's required changes; the whole post state must equal it.
- Compared exactly: every cell of every seed row (emails, calendar_events, crm_data, project_tasks), the set of new rows, `plots_data`, and the read-only `analytics_data` / `directory_emails` (Owner Q2).
- Empty cells: null and "" are the same; non-string scalars are compared as `str()` (so a stored duration 30 equals "30", but "30.0" does not). `{"$type":"Timestamp"}` cells are unwrapped. The `sent_datetime` of new emails is ignored (set by the environment). Row ids are never compared for new rows (`new` has none).
- Trace check 1: the number of successful send/reply/forward calls must equal the number of emails the task needs, so an extra or sent-then-deleted email fails (Owner Q2, Q7). A call counts as successful if `ok` and the result is not an error message ("success" in the text, or no "not found/invalid/error…" marker). Failed calls cost nothing.
- Trace check 2: a successful delete of a seed record that the task does not delete fails, even if a look-alike now sits under the same id (max-id reuse, Owner Q3/Q19). Deleting records created during the run is fine (Owner Q7).
- Trace check 3: any successful `analytics.create_plot` fails (no task asks for a plot).
- The final answer (`answer`) is never looked at, a lookup is never required, and "do nothing" passes on the no-change tasks (Owner Q6, Q11).
- Duplicate row left in the end state fails; duplicate event/task/customer deleted before the end is fine (Owner Q7).
- Updates must be in place (Owner Q19): a deleted+recreated record fails because the seed id is missing or the delete is flagged. Intermediate wrong edits are fine if the final cell is exactly the seed or the required value (Owner Q2).
- Malformed `pre`/`post`/`trace`, unknown task id, or any exception → "FAIL".

## Text comparison (Owner Q1, Q15, Q20)
- Quoted text in the request (event names 'catch-up', 'Catch up with yuki', 'Update on Supply Chain Enhancement Workshop', 'Catch up on overdue tasks', 'Discuss …', task names 'Improve …', all email subjects/bodies): equal after stripping leading/trailing whitespace only; case, punctuation, inner spaces and line breaks exact.
- Unquoted/copied text (new event name `feedback discussion`; task names `Create wireframe for dashboard`, `Fix bug in user authentication module`; the original subject in replies/forwards): case-insensitive, whitespace-stripped.
- email/028 body: real line breaks as in the request; literal `\n` or single instead of double breaks fail; no greeting/signature added.
- Emails/participants/assignees: compared case-insensitively (the environment lower-cases them); status, list, board, due_date, event_start, duration are exact canonical values (Owner Q10, Q13).
- Reply (reply_email or composed send_email): to the original sender, original subject (optional `Re:` prefix, any case, repeatable), body exactly the dictated text (no cover note).
- Forward (forward_email or composed send_email): to exactly one recipient, original subject (optional `FW:`/`Fwd:`, any case, repeatable), body contains the original body verbatim; an extra cover note is allowed unless it contains or nearly reproduces (difflib ratio ≥ 0.7) another email's body. The seed bodies contain literal backslash-n sequences; they must be copied as is.
- A single forward listing two recipients fails; one forward per person is required (email/072); forwarding the outbox copy ("FW: FW: …") is fine (Owner Q21).

## Dates and times
- Weekday names refer to the next occurrence: "Friday" = 2023-12-01 (calendar/071, multi_domain/044), "Tuesday" = 2023-12-05 (calendar/078); "December N" = 2023-12-N.
- "before 12" = starts before 12:00 (an event starting at 12:00 stays); "after 3" = starts at or after 15:00 (calendar/078 has none → no change). "first/last meeting of a day" is by start time.
- "next X meeting" = earliest event named X starting at or after now; "future" meetings = start ≥ now. An event later on 2023-11-30 is a future meeting (Owner Q4).
- "met with X in the last N days" = an event with start in [now−N days, now) (Owner Q12): sofia (3 d) yes → no change (calendar/060); amir (4 d) and carlos (7 d) no → schedule. multi_domain/051 (fatima, last past meeting 2023-11-03) → email; multi_domain/056 (yuki, 2023-11-22, under 10 days) → no change.
- "longer than 10 days" is measured from the start of the last past meeting to now.
- "first free slot / earliest time I'm free tomorrow": earliest start on 2023-12-01 within 09:00–18:00 whose whole length overlaps no existing event (touching is fine) → 13:00:00, duration "30" (half-hour = 30). Only that slot passes.
- Explicit times are taken literally even if they collide with another event: multi_domain/020 at 2023-12-11 12:00:00 for 90 min with the sender of the 2023-10-19 email (chenwei.zhang); multi_domain/044 at 2023-12-01 15:30:00 (3:30 pm, working hours) for 30 min.
- calendar/021: 14:30 + 1.5 h → 2023-12-04 16:00:00 (ends 18:00, allowed).
- "Emails from the last N days" (email/014, /017, multi_domain/044): sent at or after now−N days, no upper bound (Owner Q12). "Last/latest/most recent email" = greatest sent_datetime among all emails, no 00:00 cut-off (Owner Q4): email/069 → 00000206 (2023-11-30 14:46), email/086 → 00000188.
- "last week" (email/049) = Mon 2023-11-20 … Sun 2023-11-26 → forward 00000308 only (Owner Q17).
- "next Friday" for task deadlines: 2023-12-01 or 2023-12-08 (Owner Q8); any other date fails.
- "In 6/5 weeks" (CRM): Proposal customers of the product with last_contact_date ≤ now − 42/35 days (2023-10-19 / 2023-10-26); the seed has no row on the boundary. Result: software/6 weeks → nobody (no change); hardware/5 weeks → 00000058, 00000088, 00000132, 00000195.

## Who/what is selected
- "X's leads" = X's customers with status Lead (and the product filter); other statuses must stay untouched; none match → no change (Owner Q9): CRM/042 and CRM/063 (Lena qualified+hardware) are no-ops.
- "currently/actively working on", "in progress" = list "In Progress" only; "in review" tasks must not move (Owner Q14): PM/045, PM/058 (santiago has nothing in progress) are no-ops.
- "overdue task" = not Completed and due_date < 2023-11-30 (due today is not overdue, Owner Q16): kofi and olga have overdue tasks, carlos has none (multi_domain/089 no change).
- "Most urgent task" (PM/072, 073, 078) = the earliest due date among the person's tasks that are not Completed (a finished task is not urgent): 00000162, 00000122, 00000066. Ties would admit each tied task (none in the seed). This is my reading; the owner did not address it.
- "Person with the most completed front-end tasks" = nia.johnson (6); ties would admit each tied person.
- Directory names resolve to the only `first.last@atlas.com` address of that first name.
- Status/list/board names must be the canonical spelling ("Front end", "Backlog", …) (Owner Q13).
- New PM tasks: exactly the five fields, no other cell set.
- email/049: only the one email (00000308), email/072: the latest email with the subject (00000412, akira) to dmitri and yuki, email/054 → 00000349, email/056 → 00000415, email/068 → 00000429.

## Analytics-conditioned tasks (the analytics data is only a hash in the spec)
- multi_domain/109: condition true (stated by the owner) → the 'Discuss engaged users' meeting with nadia at 2023-12-01 13:00:00/30 is required.
- multi_domain/201: not stated. 1000 visits over 90 days (~11/day, every day has visits) make "more than 3 at any time" true, so the true branch is required (backlog task for kofi, Front end, due Dec 1 or 8, plus 'Discuss total visits' 13:00/30 with kofi). The false-branch end state (email to kofi + Sofia's Lead customers reassigned to kofi) is coded but unused.
- multi_domain/096, 120, 121: the truth was not supplied and, per Owner Q5, is NOT inferred from the trace. The verifier therefore accepts either complete admissible end state: the action done exactly (email to jinsoo.kim / backlog task for nia.johnson on Front end due Dec 1 or 8) or no change at all. Anything else (wrong text, extra rows, other person…) fails. `ANALYTICS_FACT` at the top of `verifier.py` takes True/False per task once the facts are known; `USE_TRACE_FOR_ANALYTICS` (default False) is an opt-in switch that would read the daily values the tools returned (since-date inclusive through 2023-11-29, strict comparison, Owner Q18).

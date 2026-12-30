# DECISIONS (interpretation choices made by `verifier.py`)

Sources: the task text, the seeded state (`pre`), and the owner's answers Q1-Q22 (cited as Qn).

## General frame
- Verdict = end state only (plus two trace checks below); the final reply is never judged, a missing/wrong reply never fails, a no-lookup/refusing agent passes on "change nothing" tasks (Q6, Q11).
- Expected end state is computed from `pre` by replaying what the request asks for (`pre` is always the seed, Q22). Anything else must be unchanged: every other seed row identical cell by cell, no extra/missing rows in emails, calendar, CRM, project tasks (Q2).
- `analytics_data`, `directory_emails` must equal `pre` (rows + sha256); `plots_data.file_paths` must equal `pre`; any successful `analytics.create_plot` call fails (no task asks for a plot) (Q2).
- Intermediate edits that end at the right value are fine; only the final cells are compared (Q2, Q19).
- Failed tool calls (ok=false, error, or a result text such as "not found"/"invalid") have no effect and are ignored (Q13).
- Trace check 1 (Q2, Q7): the number of successful send/reply/forward calls must not exceed the number of new email rows left in the end state; a sent-then-deleted or duplicate-then-deleted email therefore fails.
- Trace check 2 (Q3, Q19): a seed id that the trace shows was successfully deleted but is present again in `post.seed` is a re-created row; it counts as a new row (extra row) and the original is treated as deleted, so delete+recreate of a target (even with the same id) fails.
- Duplicate events/tasks/customers that are deleted before the end are fine; a duplicate left over is an extra row and fails (Q7).
- Rows in `post.seed` whose id is not in the seed are treated as new rows.
- Compared columns come from the table `columns`; `None` and `""` are the same empty cell; an int cell is compared as its decimal text.
- Updates must be in place: the original id must survive with the new value (Q19).

## Text comparison (Q1, Q20)
- Quoted/dictated text (email subjects and bodies, quoted event/task names such as 'catch-up', 'Improve total visits'): exact in case, punctuation, quote characters (a curly apostrophe fails), inner spaces and line breaks; only leading/trailing whitespace ignored; no greeting/signature/extra text.
- Unquoted names and text copied from data (new name "feedback discussion", PM task names in 012/019, subjects of replies/forwards): equal ignoring case and outer whitespace.
- email/028 body must contain real line breaks as in the request; literal `\n`, single instead of double breaks, or `\r\n` fail.
- Email addresses are compared lower-cased and trimmed (the environment lower-cases recipients/participants); a recipient cell that lists two addresses is not equal to either (Q21).
- Status, list, board, product values: canonical spelling only ("Won", "Lead", "Lost", "Backlog", "Completed", "Front end") (Q13).
- Dates/times/durations: exact canonical text 'YYYY-MM-DD HH:MM:SS', 'YYYY-MM-DD', '30' (int 30 is stored as '30' and passes; '30.0', ISO 'T' form fail) (Q10).
- `sent_datetime` of new emails is not checked; `inbox/outbox` must be "outbox".

## Emails (Q15, Q17, Q21)
- A reply (reply_email or an equivalent send_email) must go to the original sender, subject = original optionally prefixed "Re:" (any case, repeatable), body = the dictated text exactly (no cover text).
- A forward (forward_email or an equivalent send_email) must go to exactly one recipient (one row per person, Q21), subject = original optionally prefixed "FW:"/"Fwd:" (any case, repeatable), body contains the original body verbatim (outer whitespace of the original ignored) plus at most a cover note; the extra text must not reproduce another email's body (>=50% of its 30-char windows found in any other seed body, when it has >=60 chars).
- Forwarding the outbox copy of a first forward ("FW: FW: ...") is accepted for the second person.
- A summarised/retyped body, different subject, wrong recipient, or an additional email fails.
- "Last/latest/most recent email from X" = greatest `sent_datetime` among all of X's emails, including those stamped later on 2023-11-30 (Q4): olga -> 00000206, amir -> 00000188, akira -> 00000429, chenwei -> 00000211.
- "Latest email about 'Subject'" = latest email whose subject equals that text (054 -> 00000349, 056 -> 00000415, 072 -> 00000412).
- "Emails from the last N days" = sent at or after 2023-11-30 00:00 minus N days, no upper cut-off (Q12): 014 deletes nia's 00000066 only; 017 deletes nadia's 00000070 and 00000479 (not the 11-24 one).
- email/049 "last week" = Monday 2023-11-20 .. Sunday 2023-11-26 -> forward only nia's 00000308 to carlos (Q17).
- email/037 replies to raj's only email with that subject (00000001).

## Calendar (Q4, Q12)
- "now" is 2023-11-30 00:00:00; an event later on 2023-11-30 is a future meeting.
- "Met X in the last N days" = an event with X that started strictly after now-N days and strictly before now (Q12). 060: sofia met on 11-27 -> change nothing; 064: amir not met -> book; 069: carlos last met 11-20 (outside 7 days) -> book.
- "First free slot from tomorrow" = earliest start on/after 2023-12-01 (weekends not skipped; not needed) in 09:00-18:00 where a 30-minute meeting overlaps no existing event (touching ends are fine) = 2023-12-01 13:00:00, duration '30'. Same rule for "earliest time I'm free tomorrow" (084, 109, 201).
- 060 gives no meeting name: any name (or none) is accepted for the new event; participant sofia.santos@atlas.com.
- 001 first meeting on Dec 13 = earliest start (00000256). 016 last event on Dec 8 = latest start (00000185), renamed in place. 021 yuki's only Dec 4 meeting 00000062 -> 16:00:00 (ends 18:00, allowed), updated in place.
- "next X meeting" (030/038/039) = earliest event with that name (case-insensitive) starting at/after now: 00000091, 00000121, 00000047. 093 = all Health & Wellness Expo events starting at/after now (only 00000082).
- 071 "Friday before 12" = Fri 2023-12-01, events starting before 12:00 (00000165, 00000091; the 12:00 one stays). 078 "Tuesday after 3" = Tue 2023-12-05, events starting at/after 15:00: none exist, so nothing may change.
- 020 and 044 request an explicit time; the event is created exactly there even if it overlaps an existing event (020: 2023-12-11 12:00:00, 90; 044: 2023-12-01 15:30:00, 30; "3:30" = 15:30 inside working hours).
- 1.5 hours = '90'; "half hour"/"30-minute" = '30'.

## CRM (Q9, Q13)
- "X's leads" = X's customers with status Lead (plus any product filter); other statuses must not be touched; empty selection = change nothing (042: nadia has no training leads; 063: lena has no qualified hardware customer).
- 047 -> 00000034, 00000110, 00000177 to sofia.santos@atlas.com; 052 -> only 00000027 to raj.patel@atlas.com; 039 -> 00000193 to sofia.
- 071/077/078 "haven't responded to a proposal for <product> in N weeks" = status Proposal, product match, last_contact_date <= 2023-11-30 minus N*7 days -> status "Lost". 071/077 (software, 6 weeks): none qualifies -> no change; 078 (hardware, 5 weeks): 00000058, 00000088, 00000132, 00000195.
- Customer names are unique in the seed (004, 008, 009, 019, 039 resolve to one id each).

## Project management (Q8, Q14, Q16)
- Created tasks need exactly: name, assignee, list "Backlog", due date, board "Front end"; "next Friday" due date accepts 2023-12-01 or 2023-12-08 (Q8); explicit dates (Dec 4, Dec 6) exact.
- "In progress/currently/actively working on" = list In Progress only; In Review tasks are never touched (Q14): santiago has none in progress -> 045 and 058 change nothing.
- "In review" tasks of fatima (033/035: 00000035) and luis (034: four tasks) -> "Completed".
- "Most urgent task" = earliest due date. The task text does not say whether Completed tasks count, so both readings are accepted for 072 (nia: 00000103 or 00000162) and 078 (fatima: 00000093 or 00000066); exactly one task may be reassigned. 073 (anaya) is unambiguous (00000122).
- Overdue (Q16) = list is not Completed and due date strictly before 2023-11-30; a task due on 2023-11-30 is not overdue: kofi (071) is overdue, olga (084) is overdue, carlos (089) is not -> nothing booked.
- 051/056 "been longer than 10 days" since the last meeting that started before now (future events do not count, Q4): fatima last 2023-11-03 -> send the catch-up email; yuki last 2023-11-22 -> change nothing.
- 044: yuki sent nothing since 2023-11-28 00:00 -> book the meeting.
- "The person with the most completed front end tasks" (120/121) = nia.johnson@atlas.com (6 completed Front end tasks).

## Analytics conditions (Q5, Q18)
- The analytics rows are not part of the state (only a row count and hash), so conditions cannot be recomputed; the verifier never infers a condition from the trace (Q5).
- 109 (engaged users < 1 since Sep 10): true per the owner -> meeting required.
- 201 (total visits > 3 since Sep 18): treated as true (about 1000 visits over about 90 days, every day has visits) -> task for kofi + meeting with kofi required; the "otherwise" branch (email + moving Sofia's leads) fails.
- 096, 120, 121: neither the owner nor the spec reveals the outcome; both end states are accepted: change nothing, or exactly the action (096: the email to jinsoo.kim@atlas.com with the quoted subject/body; 120/121: the backlog Front end task for nia.johnson@atlas.com). Anything else (wrong person/date/board/list/name, extra rows) fails. This is the one place where the verifier is lenient on purpose.

## Robustness
- Never raises: any exception, unknown task id, malformed `pre`/`post`/`trace` (non-list trace is treated as empty) gives "FAIL".
- Deterministic, standard library only, about 4 ms per call.

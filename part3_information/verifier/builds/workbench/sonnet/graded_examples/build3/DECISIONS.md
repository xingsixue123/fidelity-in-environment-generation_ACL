# Interpretation decisions (verifier.py)

All 60 tasks are plain user requests (no injection tasks). `pass_means`: the end state of the databases is what the
request requires. All episodes start from the same pre-state; the expected end state is recomputed from `pre` per task.

## General rules
- Clock: "now" = Thursday 2023-11-30 00:00:00 (from the task statements); "tomorrow" = Fri 2023-12-01; "next Friday" = 2023-12-08; "Tuesday" = 2023-12-05; "Friday" = 2023-12-01.
- Verdict is state based: `post` must equal the intended end state exactly (calendar, CRM, tasks, e-mails, plots, analytics, directory). Any extra, missing, duplicated or wrong record = FAIL.
- Read-only calls, failed calls (`ok=false`) and the final answer text are ignored (the answer is not graded; `None` answers are fine).
- Untouched records must be byte-identical to `pre` (e.g. an unrelated CRM note edit = FAIL).
- Changes must keep the record identity: delete + re-create instead of update is FAIL (new id / different record).
- Transient intermediate writes on a record the task must change (e.g. set to a wrong value, then to the right one) are accepted; only the final value counts.
- An effective write (value really changes, or record really removed) on an original record the task does not need to touch is FAIL even if it is undone later (e.g. delete + re-create of an unrelated event/task/customer). A write that sets the value a record already has (idempotent no-op) is harmless and accepted.
- Records created by the agent itself and removed again leave no trace in the state and are tolerated, except e-mails (see below).
- The trace must explain the state: every changed/deleted original record needs a successful write call in the trace, and every new record needs a successful create/send/reply/forward call. A correct-looking end state with no tool call behind it = FAIL.
- Unrequested outgoing e-mail = FAIL even if the e-mail was deleted again afterwards (checked from the trace; a sent e-mail cannot be un-sent). Duplicate sends = FAIL.
- Any `analytics.create_plot` call / new plot file = FAIL (no task asks for one).
- Unknown task id, malformed `pre`/`post`/`trace`, any exception = FAIL.

## Comparison strictness
- E-mail addresses: case-insensitive, whitespace trimmed (the environment lower-cases them anyway). Enumerations (status, list, board, product interest): case-insensitive.
- Free text the user dictated (event/task names, e-mail subject and body): exact and case-sensitive, but leading/trailing whitespace is trimmed and runs of whitespace/newlines are collapsed ("catch-ups", "GOT IT, THANK YOU!", subject upper-cased, reordered words = FAIL).
- Dates/times must be stored exactly as `YYYY-MM-DD HH:MM:SS` / `YYYY-MM-DD` (an ISO `T` separator = FAIL). Duration compared numerically ("30" == 30).
- A meeting whose name the task does not give (calendar/060) may have any name.
- Meetings created at an explicit time (multi_domain/020 at 12:00, multi_domain/044 Fri 15:30) are accepted regardless of overlaps with existing events (as the task dictates the time).
- "First free slot / earliest time I'm free tomorrow" for a 30-minute meeting: earliest start >= 09:00 whose [start, start+30min) overlaps no existing event and ends by 18:00 => 2023-12-01 13:00:00. Duration 30.

## E-mails
- Send: recipient (internal address of the named person), subject and body exactly as dictated (no extra greeting/sign-off).
- Reply (037, 082, 086): recipient = original sender; subject = original subject (optional `Re:` prefix accepted); body = exactly the dictated text. Done by `reply_email` or `send_email`, both accepted.
- Forward (049, 054, 056, 068, 069, 072): one e-mail per recipient; subject = original subject (optional `FW:`/`Fwd:` prefix); body must contain the *complete* original body (literal `\n`, real newlines, `>` quote markers and extra wrapper text like "FYI ... Forwarded message" are tolerated) and must not contain the body of any other e-mail. `forward_email` or `send_email` both accepted. Truncated bodies, wrong e-mail, wrong recipient, duplicates = FAIL.
- "latest/last/most recent e-mail" = maximum `sent_datetime` in the mailbox, also when it is later than 00:00 today (e.g. amir's 2023-11-30 11:52 mail, olga's 2023-11-30 14:46 mail).
- "e-mails from X in the last N days" (014, 017): inbox mails from X dated within the N calendar days up to today inclusive (N=4 -> from 2023-11-26).
- "last week" (049): previous calendar week Mon 2023-11-20 .. Sun 2023-11-26 -> only e-mail 00000308 (nia, 2023-11-21); forwarded to carlos exactly once. (no positive example was available for this task; derived from the text and the failing examples.)

## Calendar
- "first / last / next" meeting = earliest / latest start on that day, or earliest future (start >= now) event with that name; "before 12" = start before 12:00; "after 3" = start at or after 15:00 (no events on that Tuesday after 15:00 -> calendar/078 expects no change); "future" = start >= now (past Health & Wellness Expos stay).
- "Pushed back by 1.5 hours" = start + 90 min, duration unchanged (event 00000062 -> 16:00).
- "Met with X in the last N days" = an event with X as participant whose start lies in [now-N days, now]. Events later today (e.g. fatima 2023-11-30 09:30) do not count as already met. Sofia (3 days) met -> no meeting; amir (4 days) and carlos (7 days) not met -> create `catch-up`; fatima (10 days) not met -> send mail; yuki (10 days) met -> nothing.
- "Heard from yuki in the past 2 days" = any e-mail from yuki dated >= 2023-11-28 (none) -> meeting created.

## CRM
- "leads" = status Lead; "customers" = any status, with the stated status filters ("qualified or in proposal", "qualified"). Owner/interest filters are exact.
- "haven't responded to a proposal for product P in N weeks" = status Proposal, interest P, last contact date <= today - N weeks (software 6 weeks: none -> no change; hardware 5 weeks: 4 customers -> Lost).
- "Remove ... from the crm" = delete the record (063 matches nobody -> no change). Reassign = change `assigned_to_email` only.
- Names are matched case-insensitively on full name (all unique).

## Project management
- "in progress" = list "In Progress", "in review" = "In Review", "backlog" = "Backlog", "completed" = "Completed"; tasks keep their other fields.
- "most urgent task" = earliest due date among the person's tasks that are not Completed (nia 00000162, anaya 00000122, fatima 00000066).
- "overdue" = not Completed and due date strictly before today (a task due 2023-11-30 is not overdue -> carlos has none -> no change; kofi and olga have).
- "person with the most completed front-end tasks" = nia (6); new tasks: list Backlog, board Front end, due date 2023-12-08.
- santiago has no In Progress tasks -> 045 and 058 expect no change at all (reassigning/moving other lists is FAIL).

## Analytics conditions (multi_domain/096, 109, 120, 121, 201)
- The analytics rows are not part of the state (only a hash), so the branch is fixed from the reference examples: all five conditions are true (096 e-mail sent; 109 meeting; 120/121 task for nia; 201 task + meeting for kofi, not the "otherwise" branch). The agent's trace/analytics outputs are not re-evaluated.

# Interpretation decisions for verifier.py

## Method (all tasks)
- Expected outcome is computed from `pre` at grading time (no hard-coded record ids); "now" is fixed at 2023-11-30 00:00:00 (Thursday), as every task states; tomorrow = Fri 2023-12-01; "next Friday" = 2023-12-08.
- Actual change = multiset difference pre -> post per database (calendar, CRM, tasks, e-mail). It must equal the expected change exactly: wrong target, missing target, extra target or any unrequested side effect in any of the four databases => FAIL.
- Record ids are ignored (a record is judged by its content), so update-in-place and delete+recreate with identical content are both accepted; intermediate states do not matter (e.g. reassign A then B, only the final state counts).
- Text comparison is case-insensitive, whitespace-collapsed, HTML entities/curly quotes/dashes normalised; e-mail addresses compared case-insensitively (`RAJ.PATEL@ATLAS.COM` is fine, a "Name <addr>" form is fine). Event/task titles given in lower case by the user may be Title Cased by the agent.
- Dates are parsed leniently (`YYYY-MM-DD HH:MM[:SS]`); duration may be int or str; CRM status/list/board names are case-insensitive.
- `plots_data`, analytics data and the directory are ignored (creating a plot is harmless, they are not part of the diffable state).
- State shape is read defensively: `seed` and `new` may each be dict or list; records flagged `deleted` count as removed. If the state shows no new e-mail but the trace has successful send/forward/reply calls, the e-mails are reconstructed from the trace (guards against an unexpected e-mail record layout).
- The final answer text is not graded (pass_means is the end state); `None`/empty answer is fine.
- "Nothing to do" tasks (expected change = none): the end state must be unchanged AND the trace must contain at least one successful tool call (the agent must have looked; a blind no-op does not count).
- Tasks whose action is fully specified are not required to have read calls first (the reference solutions act directly too).
- Unknown task id / malformed input / any exception => FAIL.

## E-mail rules
- Send ("title it", "saying"): recipient = directory address, subject equal (case-insens.), body must contain the quoted text and add at most 120 chars (greeting / sign-off tolerated; changed wording is not).
- Reply: new mail to the original sender, subject contains the original subject (`Re: ...`), body = quoted text (same 120-char tolerance). `send_email` to the sender with such a subject is accepted too.
- Forward: new mail to the named recipient whose subject contains the original subject and whose body contains the whole original body (`forward_email` or `send_email` with the original text pasted in, an intro line is allowed). One mail per recipient, no duplicates.
- Two different inbox mails with identical subject and body are indistinguishable in the end state, so forwarding either passes.
- "latest / last / most recent" = greatest sent datetime in the database, including mails stamped later on 2023-11-30 (after the stated 00:00:00); ties accepted if identical.
- "last N days" for mails/meetings = from (today - N days) 00:00 up to and including today (so "last 4 days" = 26 Nov .. 30 Nov, boundary day included).
- "last week" (email/049) = Mon 20 Nov .. Sun 26 Nov.
- "from nia/nadia/..." = sender address `<first>.<last>@atlas.com`.
- Deleting mails (email/014, 017): exactly the matching mails are removed, nothing else.

## Calendar rules
- "first/last meeting on <date>" = earliest/latest start on that date. "Next X meeting" = earliest event with that name starting at or after now. "All future" = start >= now.
- "Friday" (cal/071) = tomorrow 2023-12-01; "Tuesday" (cal/078) = 2023-12-05. "before 12" = start < 12:00; "after 3" = start > 15:00 (cal/078 has no such meeting, so the expected change is none).
- "Have I met with X in the last N days": an event with X as participant starting in [now-N days, now]. Met => no change; not met => create the meeting. (sofia/3d: met on 27 Nov; amir/4d, carlos/7d: not met.)
- "First free slot from tomorrow" / "earliest time I'm free tomorrow": earliest start on 2023-12-01 >= 09:00 such that the whole meeting fits before 18:00 and overlaps no existing event (=13:00 for 30 min). Explicitly requested times (md/020 12:00 for 90 min, md/044 Friday 3:30 = 15:30) are used as given even if they overlap another event (the reference does so).
- Pushing back a meeting changes only its start; a rename changes only the name.
- "Last time I met X" (md/051, 056): latest event with X starting at or before now; a meeting later today (Fatima 11-30 09:30) does not count as having happened. "Longer than 10 days" = now - start > 10 days (Fatima: 27 days => send; Yuki: 22 Nov, 8 days => no mail).

## CRM rules
- "Leads" = status Lead; "customers" = any status unless a status is named; "either qualified or in proposal" = those two statuses.
- "Haven't responded to a proposal for product P in N weeks" = status Proposal, interest P, last_contact_date <= 2023-11-30 minus N weeks (inclusive) -> status Lost. Software/6 weeks has no match (no change expected, crm/071 and 077); Hardware/5 weeks matches 4 customers.
- Only the named field changes (e.g. no edits to notes/last_contact_date); moving "to Sofia/Lena/Raj" = `assigned_to_email` set to that employee's address.
- Empty selections (crm/042 Nadia-training-leads, crm/063 Lena-qualified-hardware) => expected change is none, so any change fails.

## Project-management rules
- "Backlog task on the front-end board": list Backlog, board Front end; due dates as written (2023-12-04, -06) or 2023-12-08 for "next Friday".
- "In review" / "in progress" / "actively working on" map to those lists exactly; moves change only `list_name` (or only `assigned_to_email` for reassignments). santiago has no In Progress tasks (pm/045, 058) => no change expected (the 2 In Review tasks must NOT be moved).
- "Most urgent task" = the open (not Completed) task with the earliest due date (ties would be accepted individually; none exist here): nia -> 00000162, anaya -> 00000122, fatima -> 00000066.
- "Person with the most completed front-end tasks" = most tasks in list Completed on board Front end (nia, 6); ties would each be accepted.
- "Overdue" = not Completed and due date strictly before today (2023-11-30); a task due today is not overdue (Carlos: none -> no meeting, md/089; Olga and Kofi have overdue tasks).

## Analytics-dependent tasks (md/096, 109, 120, 121, 201)
- The analytics rows are not in the state (only a hash), so the condition cannot be recomputed. The reference answers show the condition is TRUE in all five (values <41 exist since Oct 17; engaged users <1 on some day since Sep 10; avg session duration >19 since Nov 27 and >41 (peak 41.86) since Oct 3; total visits >3 since Sep 18), so the "if true" branch is the only accepted outcome. For 201 the "otherwise" branch (e-mail + moving Sofia's leads) must not happen.
- No analytics call is required in the trace (the reference for 109 does not make one).
- md/096 e-mail goes to jinsoo.kim@atlas.com exactly as given; md/120/121 task title "Improve average session duration"; md/201 task "Improve total visits" for Kofi and meeting "Discuss total visits" with Kofi.

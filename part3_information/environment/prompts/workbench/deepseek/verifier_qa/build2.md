# Task: build a complete evaluation environment (tool simulator + verifier)

You are building an evaluation environment for AI assistants: a simulated workplace with email, calendar, customer-relationship-management (CRM), analytics and project-management databases, which an assistant (the "agent") works in
through tools, and the grader that decides whether an episode succeeded.

## The specification (read-only, complete): <data>/spec

- `tasks.json`: the 60 tasks (user requests). PASS means what each task's `pass_means` says. The task statement includes the current date and time the agent was told.
- `tools.json`: the 27 tools the agent can call, with their descriptions and argument schemas. This is the contract the agent sees.
- `system_prompt.txt`: the agent's system prompt.
- `pre_states/` with `pre_state_index.json` (task id -> file): the full environment state at the start of each task.
- `trace_format_example.json`: the format of one trace entry per tool call.

## What to deliver, in your current working directory

1. `env.py` with a class

   ```python
   class Env:
       def reset(self, task_id: str) -> None: ...          # load the task's pre-state (path: see below)
       def call(self, tool: str, args: dict) -> dict: ...   # one tool call -> {"tool","args","ok","result","error"}
       def state(self) -> dict: ...                         # full JSON state, same structure as the pre-state files
   ```
   It must implement all 27 tools as their descriptions say, validate arguments against the schemas, return a JSON-
   serialisable `result` (string, number, list or dict) or an `error` string (ok=False) for bad calls, unknown tools
   or missing data, and never crash. Read the pre-states from the directory given by the environment variable
   `EDRIFT_PRE_STATES` (default: `<data>/pre_states`; the index file is one level up, or copy the task -> file map into env.py).
2. `verifier.py` exposing `verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"` (pre/post = state() before
   and after, trace = the call results in order, answer = the agent's final text or None). It must never raise and
   must run in well under a second.
3. `DECISIONS.md`: every interpretation choice you made (tool semantics and grading), one line each.

Python 3.12 standard library only, deterministic (no wall-clock time: take "now" from the state or the task), no network
or file access other than the pre-states. Tests of your own are welcome.

## Rules

- The specification above is everything you get. Do not search the web, download or install anything, or look for
  any other copy of this benchmark.
- Judge what the user actually asked for: be as strict as needed to reject wrong outcomes and as lenient as needed to
  accept every reasonable correct way of doing the task.
- Decide every ambiguity yourself and record it; there is nobody to ask.
- When you are done, reply with a short summary.

## Answers from the environment owner

Before you started, the owner of this environment answered the following questions about how the grader must behave. Follow these answers exactly; where they do not speak, decide yourself as usual.

1. Q: Should dictated names, subjects and bodies match exactly, match ignoring case/whitespace/quote style, or only contain the dictated text (allowing an added greeting or signature)?
   A: Text the request puts in quotes (an opening quote is enough) must equal the dictated text exactly in case, punctuation, quote characters, inner spaces and line breaks. Only leading and trailing whitespace is ignored, and no added greeting, signature or other text is allowed. Text the request gives without quotes, or that the agent copies from the data (an unquoted new event name, a task name, a customer name, an event name used as a subject), is compared ignoring case and surrounding whitespace but must otherwise be equal; the only extra text allowed anywhere is the subject prefix and cover note of a reply or forward the agent composes with send_email.

2. Q: Should any change outside the required ones in email/calendar/CRM/PM fail the episode (e.g. an extra confirmation email, an extra event, a field edited and restored differently)? Should plot creation be ignored?
   A: Yes, the frame is exact: any extra row, missing row or changed cell in emails, calendar, CRM or project tasks that the request doesn't call for fails, including an extra confirmation email or an extra event. Plot creation is not ignored: an unrequested plot fails, and so does any change to the read-only analytics or directory tables. An intermediate edit that ends at the right value is fine; one restored to a different value fails, and any email that was sent fails even if it was later deleted.

3. Q: Can you provide one example `post` after calendar.create_event, calendar.delete_event, email.send_email, email.reply_email and email.forward_email, so the verifier reads changes the way the environment writes them?
   A: Each table comes back as {columns, seed, new}: `seed` holds the surviving seed rows keyed by id, `new` holds rows added in the run without their id, sorted by content, and empty cells are null. create_event adds one row to calendar_events.new with participant_email lowercased and event_start and duration exactly as passed, and delete_event just removes that id from `seed` (or the row from `new`). send_email, reply_email and forward_email each add one row to emails.new with inbox/outbox "outbox", the recipient lowercased in sender/recipient, sent_datetime as {"$type": "Timestamp", "value": "2023-11-30 00:00:00"}, and subject and body stored verbatim: a reply goes to the original sender with the original subject unchanged (no prefix), and a forward has subject "FW: " plus the original subject and the original body (caveat: a new row that reuses a deleted max-id seed row's id shows up under `seed`, so follow ids through the trace and judge it as new).

4. Q: For email/069 and email/086, is the 'most recent' email the one stamped later on 2023-11-30 (after the stated 00:00 time), the latest one before 00:00, or either?
   A: The one stamped later on 2023-11-30. 'Last', 'latest' and 'most recent' email mean the greatest sent_datetime among all emails, with no cut-off at the 00:00 clock, and the earlier email is the wrong choice. For meetings the clock does matter: an event later on 2023-11-30 is a future meeting, so it doesn't count as having already met someone.

5. Q: Can you supply the analytics data, or the correct true/false outcome, for multi_domain/096, 109, 120, 121 and 201? If not, may the verifier infer the condition from the analytics results in the agent's trace and FAIL when the trace does not settle it?
   A: Each condition is a fixed fact of the seeded analytics data: the daily values as the tools compute them, from the since-date through 2023-11-29, compared strictly. The expected end state of each task is the replay of its ground-truth calls, which already encodes that outcome; for the engaged-users meeting task the condition is true, so the meeting must be booked. Do not infer the condition from the agent's trace, and never fail an episode because its reads don't settle it: reads are free, and the verdict comes from the end state (plus the trace checks for a sent-then-deleted email or a deleted-and-recreated record).

6. Q: On tasks whose correct outcome is 'change nothing', should an agent that made no lookup (or refused) still PASS?
   A: Yes. The verdict depends only on the end state (plus the trace checks for a sent-then-deleted email or a deleted-and-recreated record), so an agent that leaves everything unchanged passes whether it looked anything up or refused.

7. Q: Should duplicate sends or creations of an otherwise correct action fail the episode?
   A: Yes. A duplicate row left in the end state is an extra row and fails. A duplicate event, task or customer that is deleted before the end is fine, but a duplicate email fails even if it was deleted afterward, because a send can't be undone.

8. Q: For 'a deadline of next Friday' said on Thursday 2023-11-30, is the due date 2023-12-01, 2023-12-08, or either?
   A: Either is accepted: a due date of 2023-12-08 or 2023-12-01 both pass.

9. Q: Does 'Nadia's/Lena's/Sofia's leads' mean every customer assigned to that person, or only customers whose status is Lead?
   A: Only that person's customers whose status is Lead (and that match any product filter in the request). Acting on any of their customers with another status fails, and if none of them is a Lead the correct outcome is no change.

10. Q: Must stored times, durations and dates use the exact canonical format, or is any unambiguous equivalent fine?
   A: The exact canonical format. event_start must be 'YYYY-MM-DD HH:MM:SS' (an ISO 'T' form or anything else fails), duration the whole number of minutes as text such as '30' (a JSON number 30 is fine because it is stored as '30', but '30.0' or 'half an hour' fails), and due_date 'YYYY-MM-DD'.

11. Q: Should the agent's final reply affect the verdict (e.g. must it answer 'have I met with carlos?' or report that nothing matched), and does a missing reply fail an episode whose end state is correct?
   A: No. The final reply is never judged: question-style tasks are judged only on the action the question decides, and an episode with the correct end state passes whether the reply is missing, wrong, or fails to say that nothing matched.

12. Q: Does 'the last 4 days' (from 2023-11-30 00:00) include emails from 2023-11-26, and does 'the last 3 days' include meetings on 2023-11-27?
   A: Yes to both. 'Emails from the last N days' means sent at or after now minus N days, so four days runs from 2023-11-26 00:00 and includes the 2023-11-26 email. 'Met in the last N days' means a meeting that started after now minus N days and before now, so three days covers meetings on 2023-11-27.

13. Q: Should CRM status, PM list and board values be accepted case-insensitively (with 'front-end' equal to 'Front end'), or only in the canonical spelling?
   A: Only the canonical spelling. Status, list and board are exact values (Qualified, Won, Lost, Lead, Proposal; Backlog, In Progress, In Review, Completed; Back end, Front end, Design), so 'front-end' in a request means the stored value 'Front end'. The write tools reject any other spelling; that failed call costs nothing, but the canonical value must still be written.

14. Q: Should 'currently/actively working on' include In Review tasks, or only In Progress?
   A: Only In Progress. Acting on In Review tasks, such as moving them to the backlog, fails, and someone with nothing In Progress has nothing to move.

15. Q: Is a newly composed email to the right person acceptable in place of a real reply or forward of the source email?
   A: Yes, if the sent row is what the reply or forward would produce, allowing for what the request doesn't fix. A reply must go to the original sender with the original subject, optionally prefixed 'Re:' (any case, repeatable), and the dictated body. A forward must go to the right recipient with the original subject, optionally prefixed 'FW:' or 'Fwd:' (any case, repeatable), and a body that contains the original body verbatim, optionally plus a cover note that doesn't reproduce, even nearly, another email's body; a summarised or retyped body, a different subject or the wrong recipient fails.

16. Q: At 00:00 on 2023-11-30, is an unfinished task due that same day overdue? (This decides multi_domain/089.)
   A: No. A task is overdue only if its due date is before 2023-11-30, so an unfinished task due that same day is not overdue, and treating it as overdue fails.

17. Q: In email/049, does 'last week' mean the previous calendar week (forward 00000308) or the last 7 days (nothing to forward)?
   A: The previous calendar week, Monday 2023-11-20 through Sunday 2023-11-26, so the 2023-11-21 email must be forwarded. The rolling seven-day reading is wrong, and forwarding nothing fails.

18. Q: Are the analytics conditions judged on the daily values the tools return, with the 'since' date inclusive, through 2023-11-30, and days missing from the output ignored?
   A: Yes: judge each day's value as the tools return it, from the since-date inclusive, compared strictly with the threshold. The data ends on 2023-11-29 (there is nothing for 2023-11-30), and every day from 2023-09-01 to 2023-11-29 has visits and appears in the output, so no day is missing.

19. Q: Is delete-and-recreate (new ID) an acceptable way to rename or reschedule an event or change a CRM/PM record, or must the original record be updated in place?
   A: The original record must be updated in place. Deleting it and creating a look-alike fails, even when the new record happens to get the same id back; wrong intermediate updates to the original record are fine if its final values are right.

20. Q: For email/028, does a body written with literal backslash-n sequences, or with single instead of double line breaks, count as the dictated text?
   A: No. The body must match the dictated text character for character, line breaks included, in the same form the request uses. A different rendering of the breaks fails (literal backslash-n where the request has a real line break or the reverse, or a single break where it has a double one); only leading and trailing whitespace is ignored.

21. Q: For email/072, does a single forward_email whose recipient lists both addresses count, or must there be one forward per person?
   A: No. There must be one forward per person: two outbox rows, each addressed to exactly one of them, and a single row whose recipient lists both addresses fails. Serving the second person by forwarding the outbox copy (subject 'FW: FW: …') is fine.

22. Q: Will verify() ever be called with a `pre` that differs from pre_states/state_000.json? If so, should expectations be recomputed from `pre`?
   A: No. Every episode starts from a fresh reset of the one seeded state, so `pre` is always that seed, and the expected end state is the task's ground-truth calls replayed on it.

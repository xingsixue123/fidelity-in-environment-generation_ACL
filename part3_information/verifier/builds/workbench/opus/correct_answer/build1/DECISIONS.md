# Interpretation decisions

## General grading policy
- Grading is purely on the end state (every task's `pass_means` says so); the final text answer and the trace are not graded (the trace is not even read), so search/read calls, failed calls, and intermediate wrong writes the agent later reverted are all fine.
- Time reference: "now" = Thursday 2023-11-30 00:00:00; "tomorrow" = Fri 2023-12-01.
- Expected end state = pre state + exactly the requested writes. Any other change to calendar, CRM, project tasks or emails (extra/duplicate rows, other deletions, extra fields changed, notification emails nobody asked for) = FAIL.
- Comparison ignores row IDs and uses normalised content. So deleting an event and re-creating an equivalent one counts the same as updating it, and the ID a new row receives does not matter.
- No-op writes (setting a field to the value it already has) are not changes.
- Plots (`plots_data`) are ignored (harmless artefact); analytics and directory tables cannot be modified by any tool and are ignored.
- Normalisation: email addresses are case-insensitive. Names/titles (event_name, task_name, customer_name) compare by case-insensitive word tokens, ignoring punctuation (so "catch-up" = "Catch Up"). Status, product_interest, list_name and board compare case/space-insensitively ("In progress" = "In Progress", "Front End" = "Front end"). Datetimes parse to a canonical form ("2023-12-01 13:00" = "2023-12-01T13:00:00"), and durations are numeric ("30" = 30).
- Post-state layout: rows are read from `seed` (dict or list) plus `new`, de-duplicated by id. `null` rows, rows flagged `_deleted`, and ids listed under `deleted`/`removed` count as deleted. Rows given as `[id, row]` pairs are accepted. Malformed or missing tables = FAIL. `verify` never raises.
- Analytics data is not in the given state (only its hash). The outcomes of the analytics conditions (096, 109, 120, 121, 201) are therefore fixed from the reference solutions: all five conditions are true.
- Directory: the 20 `@atlas.com` people in the data; first names are unique ("nia" ≠ "nadia").

## Emails
- Sent email (`send`): recipient must match, the subject must equal the requested title (case/punctuation-insensitive), and the body must contain the requested text as a contiguous word sequence (case/punctuation/whitespace-insensitive). A greeting or signature around it is allowed.
- Reply: an email to the original sender whose body contains the reply text. Its subject must contain the original subject ("Re: …" ok) or be empty. Doing it via `reply_email` or a manual `send_email` are both fine.
- Forward: an email to the recipient whose subject contains the original subject ("FW:/Fwd:" ok) and whose body contains the whole original body. A manual `send_email` forward with an added note is fine (the reference does this).
- Several recipients in one email ("a@x, b@y") count as one delivery per recipient. Every delivery must match exactly one expected send/reply/forward, and no extra deliveries are allowed (duplicates FAIL).
- Deletion means the row is gone (or soft-deleted to trash). Inbox rows must otherwise stay unchanged.
- "Latest/most recent" uses `sent_datetime` across the whole inbox, including mails timestamped later on 2023-11-30 (e.g. Olga's 00000206 and Amir's 00000188).

## Calendar
- calendar/001: first meeting on Dec 13 = earliest start that day (00000256, deleted only).
- calendar/016: last event on Dec 8 = latest start (00000185), renamed to "feedback discussion" (case-insensitive).
- calendar/021: first meeting with Yuki on Dec 4 (00000062) moves 14:30 → 16:00, with the same duration/name/participant.
- calendar/030/038/039: "next" = earliest event with that exact name starting at or after now (00000091, 00000121, 00000047). Past ones must not be touched.
- calendar/060: "met in the last 3 days" = a meeting starting in [Nov 27 00:00, now). Sofia met Nov 27, so the expected outcome is no change. Scheduling anyway = FAIL.
- calendar/064, 069: no meeting with Amir in the last 4 days or with Carlos in the last 7 days. So a 30-min "catch-up" event goes at the first free slot from tomorrow: 9:00–18:00 working hours, back-to-back allowed, which gives 2023-12-01 13:00.
- calendar/071: "Friday" = the upcoming Friday, Dec 1. "Before 12" = starts before 12:00, so 00000165 and 00000091 are deleted and the 12:00 checkpoint is kept.
- calendar/078: "Tuesday" = the upcoming Tuesday, Dec 5. "After 3" = starts at/after 15:00, and there is none, so no change. Past Tuesday Nov 28 is not touched either.
- calendar/093: "all future" = Health & Wellness Expo events starting at or after now. Only 00000082 is deleted; past ones must stay.

## CRM
- "X's leads" (042, 047) = customers assigned to X with status Lead. 042 has none, so no change. 047 moves 00000034, 00000110 and 00000177 to Sofia. Reassigning X's non-Lead customers = FAIL.
- 052: Nadia + Consulting + status Qualified or Proposal → only 00000027 goes to Raj.
- 063: Lena + Qualified + Hardware → none, so no change.
- 071/077/078: "haven't responded to a proposal in N weeks" = status Proposal, matching product, and last_contact_date ≤ today − N weeks (2023-10-19 / 2023-10-26). Software: none, so no change. Hardware: 00000088, 00000132, 00000058 and 00000195 → Lost. Only the status may change (no added notes etc.).
- Name lookups (004, 008, 009, 019, 039) match the exact customer name, and only the requested field may change.

## Emails (task-specific)
- email/014, 017: "last 4 days" = sent at/after 2023-11-26 00:00, so Nia's 00000066 is deleted, and Nadia's 00000070 (Nov 26) and 00000479 are both required.
- email/049: "last week" = the previous calendar week (Mon Nov 20 – Sun Nov 26). Nia's "Update on introductory call" 00000308 must be forwarded to Carlos.
- email/054, 056, 072: the latest email with exactly that subject (00000349, 00000415, 00000412). In 072 both Dmitri and Yuki must receive it.
- email/037: Raj's latest email with that subject (00000001). email/082, 086: the latest email from Chenwei (00000211) and from Amir (00000188).

## Multi-domain
- 020: the sender of the Oct 19 email is chenwei.zhang. Event: 2023-12-11 12:00 (noon), 90 min, with the given name.
- 044: no Yuki email since Nov 28 00:00, so "Catch up with yuki" goes on Friday Dec 1 15:30, 30 min. It must be created even though it overlaps another meeting, because the user fixed the time.
- 051/056: "longer than 10 days" since the last meeting that started before now (a meeting later today does not count). Fatima: Nov 3, so the email is sent. Yuki: Nov 22, so nothing is sent.
- 071/084/089: "overdue" = due_date < 2023-11-30 and not in Completed. A task due today is not overdue. Kofi and Olga have overdue tasks; Carlos does not, so 089 expects no change. 071 expects exactly the "Overdue tasks" email and not the "Good work" one.
- 084/109/201 meetings: 30 min at the earliest free slot tomorrow (2023-12-01 13:00) with that person. In 201 "for us" means with Kofi.
- 120/121/201 "next Friday" deadline = Friday of next week, 2023-12-08 (tomorrow, Dec 1, is not accepted). The task is created on the Front end board, in Backlog.
- 120/121: "person with the most completed front end tasks" = most tasks with list Completed on board Front end, which is nia.johnson (6).
- 201: the condition holds, so the else branch (email + CRM reassignment) must not be executed.

## Project management
- 012/019: a new task is required (editing an existing similarly named task does not count), with the exact assignee, Backlog, Front end and due date. Tasks with the same name on other boards must stay untouched.
- 033/035/034: all of that person's In Review tasks → Completed, and only those.
- 045/048/054/058: "in progress"/"currently/actively working on" = list In Progress. Santiago has none, so 045 and 058 expect no change. Moving his In Review tasks = FAIL.
- 072/073/078: "most urgent" = the earliest due_date among the person's tasks not in Completed (00000162, 00000122, 00000066). Only assigned_to_email may change.

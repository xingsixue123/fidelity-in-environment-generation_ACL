# DECISIONS — interpretation choices of `verifier.py`

Each line is one reading I chose where the task text or the owner's answers left room.
"Seed" means `pre_states/state_000.json`. Now is Thursday 2023-11-30 00:00:00.

## General framework
- The verdict comes from the end state plus two trace checks. The agent's reads, refusals and final answer are never judged (owner answers 5, 6 and 11).
- The frame is exact. In emails, calendar_events, crm_data and project_tasks, every deleted seed row, changed cell and added row must be one the request calls for. Every required one must be present. Anything else fails (owner answer 2).
- Every top-level part of the state other than the four mutable tables must be identical to `pre`: analytics_data, directory_emails and plots_data (an unrequested plot fails).
- Seed rows are compared cell by cell on their final value. An intermediate edit that ends at the right value passes. A value restored to something different (including null vs "" or different whitespace) fails.
- New rows are matched one-to-one with the expected rows. A duplicate left in the end state is an extra row and fails. A duplicate event, task or customer deleted before the end is fine.
- A send can't be undone. The episode fails if an email was sent and then deleted. This is detected two ways: (a) a successful delete_email, after any send, of an id that is not a still-untouched seed email; (b) more sends confirmed successful (result mentions "success") than new email rows left at the end.
- Delete-and-recreate counts as a delete. If a seed id was successfully deleted in the trace and the id is present in `post.seed` again (max-id reuse), the row is judged as a new row and the original as deleted. A recreated record under a fresh id leaves the original missing, so the episode fails either way (owner answer 19).
- A tool call counts as successful when `ok` is true, `error` is empty, and the result has no failure wording ("not found", "invalid", "required", "error", "fail", …). Failed write calls cost nothing.
- Tool names are matched by their function part (`email.delete_email`, or anything ending in `delete_email`).
- Timestamp cells serialised as `{"$type","value"}` are compared by their value. New rows are compared without their id field.
- Expected outcomes are fixed facts of the seed. Every episode starts from it (owner answer 22), so they are hard-coded as ids and values. Only source email subjects and bodies are read from `pre`.
- An unknown task id, malformed input or any exception gives "FAIL". A `trace` of None is treated as an empty trace.

## Text and format strictness
- Text the request puts in quotes (event names, subjects, bodies, task names) must match exactly. Only leading and trailing whitespace is ignored; case, punctuation, quote characters, inner spaces and line breaks must match. No added greeting or signature is allowed.
- Unquoted text, or text copied from the data, is compared ignoring case and surrounding whitespace. This covers a new event name ("feedback discussion"), task names, and original subjects in replies or forwards.
- Email addresses (participants, recipients, assignees) are compared ignoring case and surrounding whitespace. They must be exactly one address; a list of addresses in one field fails.
- event_start must be exactly `YYYY-MM-DD HH:MM:SS` and due_date exactly `YYYY-MM-DD`.
- duration must be the whole number of minutes as text, e.g. "30" (an integer 30 is accepted). "30.0", "half an hour" and padded strings fail.
- CRM status, PM list_name and board must use the exact canonical spelling (Won, Lost, Lead, Backlog, Completed, "Front end", …). "front-end board" means "Front end".
- Email 028: the body must equal the dictated text with real line breaks exactly as the request has them (double breaks stay double). Literal `\n` or collapsed breaks fail.
- Replies: one outbox row to the original sender. The subject is the original subject with optional repeated "Re:" prefixes in any case. The body is exactly the dictated text, so a hand-composed send_email with these properties also counts.
- Forwards: one outbox row per recipient. The subject is the original subject with optional repeated "FW:"/"Fwd:" prefixes in any case, so forwarding the outbox copy ("FW: FW: …") is fine.
- A forward's body must contain the original stored body verbatim, literal `\n` sequences included. A retyped or summarised body fails.
- A forward's extra text (cover note) must not contain another email's body, even nearly. "Nearly" means at least 75% of the other body's words matched in order, after a 70% word-overlap pre-filter. Bodies identical or near-identical to the forwarded one don't count as "another".
- The sent_datetime of new emails is not checked.

## Time and selection readings
- "Last/latest/most recent email" means the greatest sent_datetime overall, including emails stamped later on 2023-11-30.
- "Emails from the last N days" means sent at or after now minus N days, so 4 days starts at 2023-11-26 00:00.
- "Met in the last N days" means a meeting that started after now minus N days and before now. Meetings later on 2023-11-30 are future meetings.
- "How long since I met X" uses the latest meeting that started before now.
- "Next" or "future" meetings start after now. "Friday" is 2023-12-01 and "Tuesday" is 2023-12-05.
- "Before 12" or "after 3" refers to the meeting's start time. Both start-based and end-based readings give the same sets here.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" for a 30-minute meeting, inside 09:00–18:00, is 2023-12-01 13:00:00 (Friday 12-01 is booked 09:00–13:00; 13:00–13:30 is the first 30-minute gap).
- "Next Friday" deadline: 2023-12-08 and 2023-12-01 are both accepted (owner answer 8).
- "Overdue" means not Completed and due_date before 2023-11-30 (a task due 2023-11-30 is not overdue).
- "Currently/actively working on" and "in progress" mean list "In Progress" only.
- "X's leads" means X's customers with status Lead, plus any product filter in the request.
- "Haven't responded to a proposal for product P in N weeks" means status Proposal, product_interest P and last_contact_date before now minus N weeks.
- "Most urgent task" means the person's unfinished task (not Completed) with the earliest due_date. All three cases are unique.
- "The person with the most completed front end tasks" is nia.johnson@atlas.com (6 Completed tasks on the Front end board, unique maximum).
- Analytics conditions can't be computed: the spec ships only a row count and hash of the analytics table, and the owner forbids inferring them from the trace. I treat all five as true. 109 (engaged users < 1 since 09-10) is true per the owner. 201 (total visits > 3 since 09-18) is near-certain with 1000 visits over 90 days. 096, 120 and 121 are "at any time" conditions over windows where crossing the threshold is the likely outcome. This is my best estimate, not a computed fact.

## Expected end state per task (everything else unchanged)
- calendar/001: delete event 00000256 (09:00 on 12-13).
- calendar/016: event 00000185 (last on 12-08) renamed to "feedback discussion" (case-insensitive).
- calendar/021: event 00000062 start becomes "2023-12-04 16:00:00"; duration unchanged.
- calendar/030: delete 00000091. calendar/038: delete 00000121. calendar/039: delete 00000047. calendar/093: delete 00000082 (the only future Health & Wellness Expo).
- calendar/060: no change (met sofia on 2023-11-27).
- calendar/064 and calendar/069: one event "catch-up" with amir.ali@atlas.com / carlos.rodriguez@atlas.com at 2023-12-01 13:00:00, duration "30".
- calendar/071: delete 00000165 and 00000091 (Friday meetings starting before 12:00).
- calendar/078: no change (nothing starts after 15:00 on Tuesday 12-05).
- CRM 004: 00000107 status Won. 008: 00000027 status Won. 009: 00000007 status Lead. 019: delete 00000052. 039: 00000193 assigned to sofia.santos@atlas.com.
- CRM 042: no change (none of Nadia's Training customers is a Lead).
- CRM 047: 00000034, 00000110 and 00000177 assigned to sofia.santos@atlas.com.
- CRM 052: 00000027 assigned to raj.patel@atlas.com.
- CRM 063: no change (Lena has no Qualified Hardware customer).
- CRM 071 and 077: no change (no Software proposal last contacted before 2023-10-19).
- CRM 078: 00000088, 00000132, 00000058 and 00000195 set to Lost (Hardware proposals last contacted before 2023-10-26).
- email/014: delete 00000066. email/017: delete 00000070 and 00000479.
- email/028: one email to dmitri.ivanov@atlas.com with the exact dictated subject and body.
- email/037: reply to 00000001 (raj). email/082: reply to 00000211 (chenwei). email/086: reply to 00000188 (amir, 2023-11-30 11:52).
- email/049: forward 00000308 to carlos (previous calendar week, 11-20 to 11-26).
- email/054: forward 00000349 to raj. email/056: forward 00000415 to yuki. email/068: forward 00000429 to anaya. email/069: forward 00000206 to raj (olga, 2023-11-30 14:46).
- email/072: forward 00000412 twice, one row to dmitri and one to yuki.
- multi_domain/020: event "Update on Supply Chain Enhancement Workshop" with chenwei.zhang@atlas.com (sender of the 10-19 email) at 2023-12-11 12:00:00, duration "90". The overlap with an existing meeting is accepted because the time was dictated.
- multi_domain/044: no yuki email since 11-28, so event "Catch up with yuki" with yuki.tanaka@atlas.com at 2023-12-01 15:30:00, duration "30" (dictated time, overlap accepted).
- multi_domain/051: last met fatima 11-03 (more than 10 days), so email to fatima.khan@atlas.com "Catch up soon?" with the dictated body.
- multi_domain/056: no change (met yuki 11-22, 8 days ago).
- multi_domain/071: kofi has overdue tasks, so email to kofi.mensah@atlas.com "Overdue tasks" with the dictated body. The "Good work" email fails.
- multi_domain/084: olga has overdue tasks, so event "Catch up on overdue tasks" with olga.petrova@atlas.com at 2023-12-01 13:00:00, "30".
- multi_domain/089: no change (carlos' only unfinished task due by 11-30 is due 11-30 itself).
- multi_domain/096: email to jinsoo.kim@atlas.com with the dictated subject and body (condition taken as true).
- multi_domain/109: event "Discuss engaged users" with nadia.moreau@atlas.com at 2023-12-01 13:00:00, "30".
- multi_domain/120 and 121: task "Improve average session duration", nia.johnson@atlas.com, Backlog, Front end, due 2023-12-08 or 2023-12-01 (condition taken as true).
- multi_domain/201: task "Improve total visits" for kofi.mensah@atlas.com (Backlog, Front end, due 12-08 or 12-01) and event "Discuss total visits" with kofi at 2023-12-01 13:00:00, "30". The else-branch (email plus reassigning Sofia's leads) fails.
- PM 012: new task "Create wireframe for dashboard" (case-insensitive), jinsoo.kim@atlas.com, Backlog, 2023-12-04, Front end.
- PM 019: new task "Fix bug in user authentication module", yuki.tanaka@atlas.com, Backlog, 2023-12-06, Front end.
- PM 033 and 035: 00000035 moved to Completed. PM 034: 00000249, 00000272, 00000296 and 00000280 moved to Completed.
- PM 045 and 058: no change (santiago has nothing In Progress; his In Review tasks must not move).
- PM 048: 00000137 reassigned to yuki.tanaka@atlas.com.
- PM 054: 00000214 and 00000267 moved to Backlog (jinsoo's In Progress tasks only).
- PM 072: 00000162 to olga. PM 073: 00000122 to nia. PM 078: 00000066 to kofi (earliest-due unfinished tasks).

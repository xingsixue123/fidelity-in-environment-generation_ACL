# Verifier decisions

## General
- Verdict depends only on the end state of `calendar_events`, `emails`, `crm_data`, `project_tasks` (pass_means = "end state is what the request requires"); the final answer text is ignored.
- Tool calls in the trace are irrelevant except as secondary evidence for forward/reply emails (see below); read-only calls, failed calls and no-op writes are fine.
- Every task has a hardcoded expected diff (deletions, field updates, new records) derived from the single shipped pre-state; post must contain exactly that diff and nothing else in the four tables.
- Any unrequested change (extra deletion, extra created record, extra field changed on a target record, e.g. adding a CRM note) → FAIL.
- Duplicated writes that leave duplicate records (same email sent twice, event created twice) → FAIL.
- `plots_data` (analytics.create_plot output), `analytics_data` and `directory_emails` are ignored: plots are harmless artefacts, the other two can't be changed with any tool.
- Net effect counts: changing something and changing it back, or reassigning twice ending at the right person, is fine.
- Deleting a record and re-creating it with the expected final content (new ID) is accepted as an equivalent update.
- New records are matched by content, never by ID; matching is one-to-one (bipartite).
- State layout is read leniently: `seed` (dict or list) + `new` (list or dict, later entries override), optional `deleted`/`updated`-style keys, `None`/`_deleted` tombstones, and an email moved to a "trash" folder counts as deleted; unreadable state → FAIL.
- Unchanged-field comparison is case-insensitive, whitespace-trimmed, None == "", numeric strings compared numerically.
- Names, subjects and enum values (event_name, task_name, status, list_name, board) are compared case-insensitively, ignoring punctuation and spacing ("catch-up" == "Catch up", "Front End" == "Front end", "won" == "Won").
- Emails/participants/assignees are compared as lower-cased email addresses extracted from the field (e.g. "RAJ.PATEL@ATLAS.COM" ok).
- Datetimes are compared as parsed values (seconds optional, "T" separator ok); durations numerically (30 == "30").
- verify never raises; unknown task id, malformed pre/post, or any internal error → FAIL.

## Emails
- Sent email: recipient must be exactly the requested address(es); subject must equal the requested subject (normalised); body must contain the dictated text (normalised whitespace/punctuation/case, literal "\n" escapes = whitespace); greetings/sign-offs around it are allowed.
- Reply: new email to the original sender whose body contains the dictated text, and whose subject contains the original subject (any "Re:" prefix ok) or the trace shows a successful reply_email on the right email_id. A plain send_email is fine if it meets this.
- Forward: new email to the recipient whose subject contains the original subject and whose body contains the full original body; or the trace shows a successful forward_email of the right email_id to that recipient. A manual send_email that copies the full original email (as in the reference) is accepted; a paraphrase or truncated body is not.
- Forward to several people (email/072): one email per person, or one email listing both addresses; each requested address must get it exactly once and nobody else may.
- "Most recent/latest/last" email = the largest sent_datetime in the mailbox, even when that timestamp is later than the stated "current time" (olga 00000206, amir 00000188), matching the reference.
- "Last N days" = from now minus N days (2023-11-30 00:00 − N days) up to now: email/014 deletes only 00000066; email/017 deletes 00000479 and 00000070 (2023-11-26 10:25 is inside the window).
- "Last week" (email/049) = previous calendar week; nia's only matching email is 00000308 (2023-11-21) → forward it to carlos.

## Calendar
- calendar/001 delete 00000256 (09:00 is the first meeting on Dec 13).
- calendar/016 rename 00000185 (15:30 is the last event on Dec 8) to "feedback discussion"; any letter case ok.
- calendar/021 move 00000062 start to 2023-12-04 16:00, duration unchanged (ends exactly 18:00, allowed).
- calendar/030 delete 00000091; calendar/038 delete 00000121; calendar/039 delete 00000047 ("next" = first one after now).
- calendar/060: met sofia on 2023-11-27 (within the last 3 days) → no change required; scheduling anyway → FAIL.
- calendar/064 / 069: no meeting with amir (4 days) / carlos (7 days) → create "catch-up", 30 min, at 2023-12-01 13:00 (first free slot from tomorrow inside 9–18), with that person as participant; an event with no participant → FAIL.
- calendar/071: "Friday" = 2023-12-01; "before 12" = starting before 12:00 → delete 00000165 and 00000091 only (00000237 starts at 12:00).
- calendar/078: "Tuesday" = 2023-12-05; no meeting starts after 15:00 (00000060 ends at 15:00) → no change.
- calendar/093: only future Health & Wellness Expo is 00000082 → delete it, keep past ones.

## CRM
- "leads" means customers in status Lead (matches the reference): crm/042 → no change (Nadia has no Training customers in Lead); crm/047 → 00000034, 00000110, 00000177 to sofia.santos.
- crm/004 00000107→Won; crm/008 00000027→Won; crm/009 00000007→Lead; crm/019 delete 00000052; crm/039 00000193→sofia.santos; crm/052 00000027→raj.patel.
- crm/063: Lena has no Qualified + Hardware customers → no change.
- "Haven't responded to a proposal in N weeks" = status Proposal, matching product, last_contact_date before now − N weeks: crm/071 and crm/077 (Software, 6 weeks) → nobody, no change; crm/078 (Hardware, 5 weeks, before 2023-10-26) → 00000195, 00000058, 00000132, 00000088 to Lost.

## Project management
- New tasks go to the Backlog list on the "Front end" board with the given assignee and due date; pm/012 "Create wireframe for dashboard" jinsoo 2023-12-04; pm/019 "Fix bug in user authentication module" yuki 2023-12-06.
- "In review" = list "In Review": pm/033 & pm/035 → 00000035 Completed; pm/034 → 00000249, 00000272, 00000296, 00000280 Completed.
- "In progress" / "currently (actively) working on" = list "In Progress" only: pm/045 and pm/058 (santiago has none) → no change; pm/048 00000137→yuki; pm/054 00000214 & 00000267→Backlog.
- "Most urgent task" = earliest due date among the person's not-Completed tasks: pm/072 00000162→olga; pm/073 00000122→nia; pm/078 00000066→kofi.

## Multi-domain
- md/020: sender of the Oct 19 email is chenwei → event "Update on Supply Chain Enhancement Workshop", chenwei, 2023-12-11 12:00, 90 min.
- md/044: no yuki email since 2023-11-28 → event "Catch up with yuki", yuki, Friday = 2023-12-01 15:30, 30 min (booked even though it overlaps another meeting, as the user fixed the time).
- md/051: last past meeting with fatima was 2023-11-03 (>10 days; the 2023-11-30 09:30 one hasn't happened yet) → send the email; md/056: met yuki 2023-11-22 → no change.
- "Overdue" = due date before 2023-11-30 and not Completed: md/071 kofi has some → send "Overdue tasks" email; md/084 olga has some → event "Catch up on overdue tasks" 2023-12-01 13:00 30 min; md/089 carlos has none (earliest is due today) → no change.
- Analytics data is not in the state; condition outcomes taken from the reference (all true): md/096 send the email to jinsoo; md/109 event "Discuss engaged users" with nadia 2023-12-01 13:00; md/120 & md/121 create task; md/201 create task + event, and no email/CRM changes (the "otherwise" branch must not run).
- "Next Friday" (said on Thursday 2023-11-30) = 2023-12-08; 2023-12-01 → FAIL.
- "Person with the most completed front end tasks" = nia.johnson (6 Completed on the Front end board) for md/120/121.
- "Earliest time I'm free tomorrow" for a 30-min meeting = 2023-12-01 13:00 (09:00–13:00 booked, 13:30 next meeting).

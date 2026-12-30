# DECISIONS (interpretation choices behind `verifier.py`)

All 60 tasks are plain user requests (no injection tasks) that share one pre-state (`state_000.json`).
"Now" for every task = Thursday 2023-11-30 00:00:00 ("tomorrow" = Fri 2023-12-01).
Expected outcomes are computed from `pre` at grading time (not hard-coded row ids), so they follow the data.

## General rules
- PASS = the pre->post diff of the four mutable tables (calendar_events, crm_data, emails, project_tasks) equals the expected change set EXACTLY. Missing change, wrong value, or any collateral change (extra delete / edit / create) = FAIL.
- Table content = `seed` rows + `new` rows (a `new` row with an existing id overrides); rows missing from `post` are deletions (also honours `deleted`/`deleted_ids`/`removed` markers if present). Created rows = ids not in `pre`.
- `analytics_data`, `directory_emails` (hash only) and `plots_data` are ignored; making a plot is harmless. The final answer text is not graded (the task `pass_means` is about end state).
- Only fields named by the task may change; e.g. a status update that also edits notes/follow-up date FAILs.
- Value comparison: names/subjects/bodies case-insensitive, whitespace/dash/quote-normalised (literal `\n` treated as whitespace); enumerations (status, list, board, interest) ignore case, spaces and hyphens ("front-end" == "Front end"); e-mail addresses case-insensitive; dates must be ISO `YYYY-MM-DD`; `event_start` is parsed (`T` or space, seconds optional); durations compared as integers.
- A person named by first name maps to the `first.last@atlas.com` address found in the data; a recipient must be that exact address (a bare first name is wrong).
- Sent mail (send / forward / reply) is judged from SUCCESSFUL trace calls (`ok` true and result not error-looking). Every expected mail must be present exactly once and ANY other successful send/forward/reply FAILs (duplicates, wrong recipient, unrequested notification mails). New outbox rows appearing in `emails` are tolerated (at most one per successful send call), nothing else in `emails` may change unless the task deletes mail.
- Mail body check = the requested text is CONTAINED in the body (greeting/sign-off around it is accepted); subject must equal the requested title. Forwarding must use `email.forward_email` with the right email id and recipient; replying must use `email.reply_email` on the right id (a plain `send_email` to the original sender with the text is also accepted as an equivalent reply).
- Tasks whose correct end state is "no change" (see below): any state change FAILS, and the agent must have made at least one successful read call in the relevant domain (an episode that never looked at the data does not PASS merely because nothing changed).
- Explicit user times are honoured even if they overlap an existing meeting (44: Fri 15:30 overlaps the 15:00-17:00 brainstorming; 20: Dec 11 12:00 overlaps kofi's 11:30-13:00). The 9am-6pm rule is only a bound for slots the agent has to choose.
- "Earliest/first free slot tomorrow" = earliest start (09:00 or the end of an existing event) within 09:00-18:00 such that the new meeting overlaps no existing event (touching ends are fine). On 2023-12-01 that is 13:00. Only that slot is accepted.
- "Reschedule" (calendar/021) may be done by updating `event_start` in place or by delete + re-create of an identical event at the new time; duration, name, participant must stay.
- Ties in "most urgent" / "most completed" would accept any of the tied candidates (none exist in this data).

## Calendar
- 001 first meeting on Dec 13 = earliest start (09:00, id 256). 016 last event Dec 8 = latest start (strategic planning meeting) renamed to "feedback discussion".
- 021 only yuki meeting on Dec 4 (14:30) moves +90 min to 16:00, duration unchanged.
- 030/038/039 "next X meeting" = earliest event with that exact name whose start >= now (past instances must stay).
- 060/064/069 "met with P in the last N days" = an event with P starting in [now-N days, now]. sofia (3d) HAS met (Nov 27) -> no-op, nothing scheduled. amir (4d) and carlos (7d) have not -> one 30-minute event with that person at 13:00 Dec 1, named 'catch-up' (060 has no name given: any name accepted). Meetings later today (Nov 30) do not count as "met" (not happened yet at 00:00).
- 071 "Friday" = Dec 1; meetings starting before 12:00 (09:00 and 10:00 ones); the 12:00 one stays.
- 078 "Tuesday after 3": next Tuesday = Dec 5 has no meeting starting after 15:00 (no Tuesday in the data does) -> no-op.
- 093 all FUTURE (start > now) "Health & Wellness Expo" events = only Dec 14 (id 82); the six past ones must stay.

## CRM
- 004/008 -> status Won, 009 -> Lead (names are unique). 019 delete Jaden White. 039 reassign Jamie Martin to sofia.santos@atlas.com.
- "leads" = customers with status Lead; "customers" with explicit stage = that status. 042 (Nadia's Lead + Training) matches nobody -> no-op; reassigning Nadia's non-lead training customers FAILs. 047 -> the 3 Lena Lead+Services rows to Sofia. 052 -> Nadia's Consulting customers with status Qualified/Proposal (1 row) to Raj.
- 063 Lena's Qualified + Hardware customers: none -> no-op (no deletions).
- 071/077/078 "hasn't responded to a proposal for product P in N weeks" = status Proposal, interest P, last_contact_date strictly older than now-N weeks; set status Lost. Software/6 weeks matches nobody (no-op); Hardware/5 weeks = 4 customers (ids 88, 132, 58, 195; id 195 was last contacted 36 days ago, id 37 only 29 days ago and stays).

## E-mail
- 014/017 delete the person's mails sent since now-4d (Nov 26 00:00 on): nia -> 1 mail, nadia -> 2 mails (incl. Nov 26 10:25).
- 037 reply to raj's mail with that subject (id 1). 049 the only nia mail "Update on introductory call" (Nov 21 = last week) forwarded to carlos. 054/056 latest mail with that subject (by sent time). 068/069/082/086 "most recent/latest mail from X" = max sent time in the data (also mails time-stamped later on Nov 30). 072 latest mail with the subject forwarded to both dmitri and yuki (two forwards).
- 028 send to dmitri.ivanov@atlas.com, subject exactly the given title, body containing the whole dictated text.

## Multi-domain
- 020 sender of the Oct 19 mail (chenwei) -> one 90 min event named as the subject at 2023-12-11 12:00.
- 044 yuki has sent no mail since Nov 28 -> create 'Catch up with yuki', 30 min, Dec 1 15:30 with yuki.
- 051/056 "longer than 10 days" = last meeting that has started (start <= now) is more than 10 days before now. fatima (Nov 3) -> send the 'Catch up soon?' mail; yuki (Nov 22, 8 days) -> no-op.
- 071 overdue = not Completed and due_date < 2023-11-30 (due today is not overdue). kofi has overdue tasks -> send 'Overdue tasks' mail only (the 'Good work' mail would FAIL). 084 olga has overdue -> 30 min 'Catch up on overdue tasks' with olga at the first free slot (13:00 Dec 1). 089 carlos has none (only a task due today) -> no-op.
- 096/109/120/121/201 depend on analytics values that are NOT in the state, so the condition is evaluated from the trace: successful results of the matching analytics tool (avg session -> `get_average_session_duration`, engaged users -> `engaged_users_count`, total visits -> `total_visits_count`) on days from the "since" date through 2023-11-30. Any day satisfying the comparison (strict < or >) -> condition true (even from a partial range). Condition false is only accepted if the queried ranges cover [since, 2023-11-29] completely (a missing time bound = unbounded). No usable analytics result in the trace, or incomplete coverage without a proof of "true" -> FAIL (the agent acted/abstained without checking).
- True branches: 096 mail to jinsoo.kim@atlas.com; 109 30-min 'Discuss engaged users' with nadia at the first free slot; 120/121 backlog task 'Improve average session duration' on the Front end board for nia.johnson (6 completed front-end tasks, unique maximum); 201 backlog task 'Improve total visits' for kofi on Front end + 30-min 'Discuss total visits' with kofi at the first free slot (no mail, no CRM change). False branches: 096/109/120/121 no-op; 201 'New leads for you' mail to kofi and Sofia's Lead-status customers reassigned to kofi.
- "deadline of next Friday" (today is Thursday): both Dec 1 (coming Friday) and Dec 8 (Friday of next week) are accepted.

## Project management
- 012/019 create exactly one task on the Front end board, list Backlog, given name/assignee/due date (2023-12-04 / 2023-12-06).
- 033/035 fatima In Review -> Completed (1 task); 034 luis (4 tasks). "In review" = list_name In Review only.
- "in progress" / "actively working on" = list In Progress. 045/058: santiago has no In Progress task -> no-op (moving his In Review tasks FAILs). 048 chenwei's single In Progress task -> yuki. 054 jinsoo's two In Progress tasks -> Backlog.
- 072/073/078 "most urgent task" = the person's task with the earliest due date among tasks NOT Completed (a finished task is not urgent): nia -> 162, anaya -> 122, fatima -> 66; only assigned_to_email changes.

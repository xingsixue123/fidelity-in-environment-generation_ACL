# Decisions

One line per interpretation choice. "Owner" = the environment owner's answers; where they speak they are followed exactly.

## Environment: data and state

- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states/`); the task -> file map is embedded in `env.py` (falls back to `../pre_state_index.json` for an unknown id; a task id found in neither raises `ValueError` from `reset`).
- "Now" is 2023-11-30 00:00:00 for every task (taken from the task statements, embedded per task); the wall clock is never used.
- `state()` returns the pre-state structure: each mutable table is `{columns, seed, new}`. `seed` holds the rows whose id is a pre-state seed id, keyed by id; `new` holds every other row with the id column removed, sorted by `json.dumps(row, sort_keys=True)`; empty cells are `null` (owner answer 3).
- New ids are 8-digit, zero-padded, max(current ids)+1, so after deleting the max-id row its id is reused and the new row shows up under `seed` (owner answer 3 caveat).
- New emails get `inbox/outbox` "outbox", the recipient lowercased in `sender/recipient`, and `sent_datetime` `{"$type": "Timestamp", "value": "2023-11-30 00:00:00"}`. Tool outputs show the plain string.
- `analytics_data` and `directory_emails` are read-only. `state()` returns their pre-state summaries (`{rows, sha256}`) unchanged.
- The directory's 20 rows are not in the spec. It is rebuilt as the 20 distinct `@atlas.com` addresses in the seeded data, which matches the row count exactly.
- The 1000 analytics rows are not in the spec. `env.py` builds a deterministic stand-in (sha256-counter PRNG, no `random`) with the documented columns, string-typed cells, visitor ids "000"–"999" and every day 2023-09-01..2023-11-29 visited (none on 11-30, per owner answer 18). The facts the tasks depend on are forced to hold: engaged users 0 on some day since 09-10, avg duration <41 since 10-17, >19 since 11-27, >41 since 10-03, and visits >3 since 09-18.
- `plots_data.file_paths` gets one entry per successful `create_plot`, duplicates included.

## Environment: calls and validation

- `call` always returns `{"tool","args","ok","result","error"}`. On success `error` is null. On failure `ok` is false, `result` is null and `error` is a message. Exceptions are caught, so `call` never raises.
- Unknown tool names give `unknown tool '<name>'`, matching the trace example. Only the 27 names in tools.json are accepted (no `crm.`/`directory.` aliases).
- Calling a tool before `reset` is an error, not a crash.
- `args` must be a JSON object (null counts as `{}`). Unknown parameter names are rejected. Parameters a tool can't work without are required even when the docstring says "optional" (ids, fields, new values, recipients, bodies, create fields).
- Every value must be a string. JSON numbers are accepted, and stored as their text, only for `duration`, `new_value`, `customer_phone` and `visitor_id`, so `30` becomes "30" and `30.0` becomes "30.0" (owner answer 10). Booleans, lists and objects are rejected. Empty or whitespace strings count as missing.
- Enumerated values must use the exact canonical spelling (owner answer 13): CRM status and product_interest, PM list_name and board, the `field` of every get/update tool, traffic_source, value_to_plot and plot_type.
- Free-form dates, times and durations on write (`event_start`, `duration`, `due_date`, CRM dates) are stored exactly as passed, mirroring the owner's environment (answer 3). The grader, not the tool, enforces the canonical format.
- Email addresses are lowercased on write: participant_email, recipient, assigned_to_email and customer_email.
- `assigned_to_email` on PM create/update and CRM add/update must be one of the 20 directory addresses (case-insensitive).
- Recipient and participant addresses only need to contain "@" and a dot in the domain. A string listing several addresses is stored as one lowercased recipient (it is not split), as in the owner's environment (answer 21).
- `reply_email` sends to the source email's sender/recipient with the source subject unchanged (no prefix) and the body as given (owner answer 3).
- `forward_email` sends "FW: " + source subject with the source body verbatim. The source may be any email, outbox copies included.
- In `get_*_information_by_id`, `field` is optional: if it's omitted, the whole record is returned.
- `email.get_email_information_by_id` accepts the documented field names `sender` and `sent_date` as well as the stored column names. The result is keyed by the name requested.
- Ids are matched exactly after trimming whitespace. Numeric ids are not zero-padded, except visitor ids, which are padded to 3 digits.
- `calendar.search_events` requires every whitespace-separated query term (case-insensitive, surrounding quote characters stripped) to appear in event_name + participant_email.
- `search_events` date filters: `time_min` is compared with the event's end (start + duration) and `time_max` with its start, both inclusive. A bare date in `time_max` means the end of that day. Results are chronological, at most 5.
- `email.search_emails` requires every query term to appear in subject + body + sender combined. `date_min`/`date_max` are inclusive on the date part. Results are newest first, at most 5.
- `search_customers` needs at least one filter. Name, email and assignee match as case-insensitive substrings. Status and product match ignoring case and punctuation. Date min/max are inclusive. Results are in id order, at most 5.
- `search_tasks` needs at least one filter. Name, assignee and due_date match as case-insensitive substrings. List and board match ignoring case, spaces and hyphens ('front-end' finds 'Front end'). Results are in id order, at most 200.
- A search with no hits returns `[]` with ok=true. A missing record (get, update, delete, reply, forward) is an error.
- `find_email_address` matches the name as a case-insensitive substring of the address, or by all name parts appearing in the local part ("Yuki Tanaka"). It returns a list, possibly empty.
- The analytics count and average tools return `{date: value}` for every day in the inclusive range that has visits. Averages are rounded to 2 decimals. `traffic_source_count` includes days where the count is 0 and requires `traffic_source`.
- `create_plot` requires `time_min`, `time_max` and `value_to_plot`. `plot_type` is optional, and the path is `plots/{time_min}_{time_max}_{value_to_plot}[_{plot_type}].png`, which matches both the docstring format and its example.

## Grader: general

- `pre` is always the seed (owner answer 22). Each task's expected end state is hard-coded in `verifier.EXPECTED`, derived from the seed. `pre` is used for the baseline and for source email content.
- The frame is exact (owner answer 2). The deleted ids must equal the expected set. Every surviving seed row must be identical to `pre`, except the expected cells, which must match their matcher. New rows must match the expected new rows one-to-one, so duplicates fail (owner answer 7).
- `analytics_data`, `directory_emails` and `plots_data` must equal `pre`, so any plot fails (owner answer 2).
- Only the end state counts for intermediate history (owner answers 2, 7, 19). Wrong intermediate edits that end at the right value pass. A record created and then deleted passes. A field restored to a different value fails.
- Re-created records (owner answer 19): if a successful create call in the trace returned a seed id, that seed row is judged as deleted plus a new row. A changed seed email row is always judged as a new email, because emails can't be edited. Delete-and-recreate therefore fails even when the id comes back.
- Sent emails (owner answers 2 and 7): if the trace has more successful send/reply/forward calls than there are new email rows at the end, an email was sent and then deleted, which fails. A call counts as successful when ok=true and, if its result is a string, it contains "success".
- The final answer is never read (owner answer 11). Reads and failed calls are free (owner answers 5, 6, 13).
- Malformed or missing inputs, unknown task ids, or any internal error give "FAIL". `verify` never raises and takes about 1 ms (cover-note checks are linear-time).

## Grader: text and value matching

- Text the request quotes (an opening quote is enough) must equal the agent's text after trimming leading and trailing whitespace. Case, punctuation, quote characters, inner spaces and line breaks must match, so literal `\n` vs a real newline, or single vs double breaks, fail (owner answers 1, 20).
- Unquoted text, or text copied from the data, is compared ignoring case and surrounding whitespace (owner answer 1). This covers the event name 'feedback discussion' and the task names in project_management/012 and 019.
- Email addresses are compared case-insensitively after trimming. The field must hold exactly one address, so a recipient listing two people fails (owner answer 21).
- `event_start` must be exactly 'YYYY-MM-DD HH:MM:SS'. `due_date` must be exactly 'YYYY-MM-DD'. Status, list and board must be exactly canonical (owner answers 10, 13).
- `duration` must be the text of the whole number of minutes ('30'). A stored JSON integer 30 is also accepted; '30.0' and words fail (owner answer 10).
- "Next Friday" accepts a due date of 2023-12-08 or 2023-12-01 (owner answer 8).
- A reply must go to the source sender, with the source subject optionally prefixed by `Re:` (any case, repeatable, spaces optional; compared ignoring case and surrounding whitespace) and the dictated body. It may come from `reply_email` or `send_email` (owner answer 15).
- A forward must go to the right recipient, with the source subject optionally prefixed by `FW:`/`Fwd:` (any case, repeatable). It may come from `forward_email` or `send_email` (owner answer 15).
- A forward's body must equal the source body or contain it verbatim (stored literal `\n` sequences included, so a retyped body fails).
- Any text beyond the source body in a forward is a cover note. It fails if it contains at least 80% of another email's word bigrams. Bodies that are near-copies of the source email itself are skipped, because reproducing them can't be told apart from repeating the source.
- `inbox/outbox` and `sent_datetime` of new emails are set by the environment and are not graded.
- Two rows with identical content can't be told apart: forwarding a different email with the same subject and body passes, because the verdict comes from the end state.

## Grader: reading of each request (seed facts that decide it)

- Meetings: "my meetings" means every event in the calendar. "Next X" is the earliest event named X (case-insensitive) starting after now. "First/last on day D" is by start time on D.
- calendar/001: delete 00000256 (09:00, the first event on 2023-12-13).
- calendar/016: rename 00000185 (15:30, the last event on 2023-12-08) to "feedback discussion".
- calendar/021: "Push back by 1.5 hours" means start 90 minutes later. 00000062 moves 14:30 → '2023-12-04 16:00:00'; duration unchanged.
- calendar/030: delete 00000091 (the next Year-End Performance Assessment, 2023-12-01). calendar/038: delete 00000121 (next Quarterly Sales Review). calendar/039: delete 00000047 (next "team evaluation", 2023-12-18; "performance evaluation" events don't count).
- "Met in the last N days" means a start after now−N days and before now (owner answer 12).
- calendar/060: Sofia was met on 2023-11-27, so no change. calendar/064: no Amir meeting since 11-26, so book. calendar/069: no Carlos meeting since 11-23 (11-20 is outside the window), so book.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" is the earliest 30-minute window on 2023-12-01 from 09:00 that overlaps no event: 2023-12-01 13:00:00 (12:00–13:00 is busy and 13:30 is taken).
- New meetings get the dictated quoted name and the person's directory address: 'catch-up' for calendar/064 and 069, 'Catch up on overdue tasks' for multi_domain/084, 'Discuss engaged users' (Nadia) for 109, 'Discuss total visits' (Kofi) for 201.
- calendar/071: "Friday" is 2023-12-01 and "before 12" means a start before 12:00, so delete 00000165 and 00000091; 00000237 starts at 12:00 and stays.
- calendar/078: "Tuesday" is 2023-12-05 and "after 3" means a start after 15:00. No event qualifies (00000060 ends at 15:00), so no change. The past Tuesday would give the same result.
- calendar/093: the only future Health & Wellness Expo is 00000082, so delete it.
- CRM name lookups: 004 sets 00000107 (Quinn Harris) to Won, 008 sets 00000027 (Jordan Jones) to Won, 009 sets 00000007 (Jamie Davis) to Lead, 019 deletes 00000052 (Jaden White), and 039 reassigns 00000193 (Jamie Martin) to sofia.santos@atlas.com.
- "X's leads" means X's customers with status Lead (owner answer 9). 042: Nadia has no Training Lead, so no change. 047: Lena's Services Leads 00000034, 00000110 and 00000177 go to Sofia.
- customer_relationship_manager/052: Nadia's Consulting customers that are Qualified or Proposal is just 00000027, which goes to raj.patel@atlas.com.
- customer_relationship_manager/063: Lena has no Qualified Hardware customer, so no change.
- "Haven't responded to a proposal for product P in N weeks" means status Proposal, product P, and last_contact_date before now − N weeks.
- CRM 071/077 (Software, cutoff 2023-10-19): no match, so no change (the earliest is 2023-10-29). The answer is the same with `<=`.
- customer_relationship_manager/078 (Hardware, cutoff 2023-10-26): 00000058, 00000088, 00000132 and 00000195 become Lost. No customer sits on the boundary.
- "Emails from the last N days" means sent at or after now−N days (owner answer 12). email/014: delete Nia's 00000066. email/017: delete Nadia's 00000070 (11-26) and 00000479.
- email/028: one new email to dmitri.ivanov@atlas.com with the exact quoted subject and body, using real line breaks as in the request.
- email/037: reply to 00000001 (Raj's only email with that subject).
- "Latest / most recent / last email" is the greatest sent_datetime with no 00:00 cut-off (owner answer 4).
- Forwards: email/054 forwards 00000349 to Raj, 056 forwards 00000415 to Yuki, 068 forwards 00000429 (Akira's latest) to Anaya, and 069 forwards 00000206 (Olga, 2023-11-30 14:46) to Raj.
- email/072: forward 00000412 twice, as two rows, one to Dmitri and one to Yuki (owner answer 21).
- Replies: email/082 replies to 00000211 (Chenwei's latest) and 086 to 00000188 (Amir, 2023-11-30 11:52).
- email/049: "last week" is Mon 2023-11-20 to Sun 2023-11-26 (owner answer 17), so forward 00000308 to carlos.rodriguez@atlas.com.
- multi_domain/020: the 2023-10-19 email 00000452 is from chenwei.zhang@atlas.com. Create the event 'Update on Supply Chain Enhancement Workshop' at '2023-12-11 12:00:00' for 90 minutes. The 11:30 stand-up conflict is ignored because the user fixed the time.
- multi_domain/044: Yuki has sent nothing since 2023-11-28 (latest 11-26), so create 'Catch up with yuki' on Friday 2023-12-01 at 15:30 ("3:30" read as pm because of the 9am rule) for 30 minutes.
- "Longer than 10 days since we met" uses the last meeting that started before now; later-today meetings don't count (owner answer 4).
- multi_domain/051: Fatima was last met 2023-11-03, so send the email. multi_domain/056: Yuki was met 2023-11-22 (8 days ago), so no change.
- "Overdue" means due before 2023-11-30 and not Completed (owner answer 16).
- multi_domain/071: Kofi has overdue tasks, so send only the 'Overdue tasks' email. 084: Olga has overdue tasks, so book the meeting. 089: Carlos's only unfinished task is due 11-30, so no change.
- Analytics conditions are fixed facts (owner answer 5). 109 is true (owner). 096 (avg <41 since 10-17), 120 (avg >19 since 11-27), 121 (avg >41 since 10-03) and 201 (visits >3 since 09-18) are taken as true. The spec has no analytics rows; the thresholds sit inside the plausible range of daily averages, which makes all three duration conditions likely, and 1000 visits over 90 days makes the visits condition near-certain.
- multi_domain/096: send the email to jinsoo.kim@atlas.com. multi_domain/109: book the meeting with nadia.moreau@atlas.com.
- multi_domain/120 and 121: create 'Improve average session duration' (Backlog, Front end, next Friday) for nia.johnson@atlas.com, who has the most completed Front end tasks (6, next best 3).
- multi_domain/201: take the "true" branch only: the task 'Improve total visits' for kofi.mensah@atlas.com (Backlog, Front end, next Friday) plus the meeting 'Discuss total visits' with Kofi at 2023-12-01 13:00. No email and no CRM change.
- project_management/012 and 019: create the new Backlog / Front end task with the given name (case-insensitive), the person's directory address and the date. Existing same-named tasks are left untouched.
- Moving In Review tasks to Completed: project_management/033 and 035 move 00000035 (Fatima). 034 moves 00000249, 00000272, 00000296 and 00000280 (Luis).
- "In progress" / "currently or actively working on" means In Progress only (owner answer 14). 045 and 058: Santiago has none, so no change.
- project_management/048: 00000137 goes to Yuki. 054: 00000214 and 00000267 go to Backlog.
- "Most urgent task" is the earliest due date among the person's tasks that are not Completed, overdue ones included; there are no ties. 072: 00000162 goes to Olga. 073: 00000122 goes to Nia. 078: 00000066 goes to Kofi.

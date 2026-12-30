# DECISIONS

One line per interpretation choice. "Now" is 2023-11-30 00:00:00 (Thursday) for every task.

## Environment: loading and state

- Pre-states come from `$EDRIFT_PRE_STATES` (default: the spec `pre_states` dir). The task -> file map comes from `../pre_state_index.json` when readable, otherwise from the copy in env.py. Only the file's basename is joined to the pre-states dir.
- An unknown task id in `reset` loads `state_000.json`, the one seed every task uses (owner answer 22). It does not raise.
- "Now" is fixed in env.py (`TASK_NOW`, copied from the task statements). No wall clock is used anywhere.
- `state()` returns each table as `{columns, seed, new}`. `seed` holds the live rows whose id was in the original seed, keyed by id. `new` holds every other row, without its id column and sorted by `json.dumps(row, sort_keys=True)`. Row keys are sorted and empty cells are `null`.
- A row created in the run that reuses a deleted seed id (only possible for the max id) appears under `seed`, as the owner described.
- `analytics_data`, `directory_emails` and `plots_data` are copied through unchanged. Only `create_plot` changes `plots_data.file_paths`.
- New ids are the highest numeric id currently in the table plus 1, zero-padded to 8 digits. So deleting the max-id row and then creating a row reuses that id.
- Each new email row gets `inbox/outbox` = "outbox", the recipient lowercased in `sender/recipient`, and `sent_datetime` = `{"$type":"Timestamp","value":"2023-11-30 00:00:00"}`. Subject and body are stored verbatim.
- Tool outputs show any Timestamp object as its plain `"YYYY-MM-DD HH:MM:SS"` string.

## Environment: synthetic data

- Analytics visits are synthesised because the pre-state only has `{rows: 1000, sha256}`. There are 1000 deterministic rows (seeded PRNG) covering 2023-09-01..2023-11-29, at least 4 visits every day, and nothing on 2023-11-30.
- The synthetic visits are shaped to agree with the grader's analytics outcomes:
  - a day since 09-10 with 0 engaged users;
  - daily average session durations both below and above 41 since October;
  - averages above 19 on 11-27..29;
  - daily visits above 3.
- Visitor rows mirror the documented example: string fields `date_of_visit`, `visitor_id` ("000".."999"), `page_views`, `session_duration_seconds` (e.g. "10.0"), `traffic_source`, and `user_engaged` ("True"/"False").
- The company directory (pre-state has only `{rows: 20, sha256}`) is the 20 atlas.com addresses used throughout the seed data. "Sam", the user, is not in it.

## Environment: argument validation

- Arguments are validated against the descriptions (tools.json `parameters` are empty). These calls return `ok=false` with an explanatory error:
  - unknown argument names;
  - non-string values (ints are allowed only for `duration`, and for `new_value` when updating a duration);
  - non-object `args`;
  - unknown tools.
- A `null` argument counts as not given. Arguments the operation cannot do without are required, even where the docstring says "optional": ids, names, the write fields, `field`/`new_value`, `recipient`/`subject`/`body`, `traffic_source`, and all four `create_plot` args.
- Write tools validate formats strictly:
  - `event_start` must be exactly `YYYY-MM-DD HH:MM:SS` (an ISO `T` form is rejected);
  - dates must be `YYYY-MM-DD`;
  - `duration` must be a positive whole number of minutes, either an int (stored as its text, 30 -> "30") or a digit string without a leading zero ("30.0" and "half an hour" are rejected).
- Write tools accept only the canonical enum spelling (Qualified/Won/Lost/Lead/Proposal; Software/Hardware/Services/Consulting/Training; Backlog/In Progress/In Review/Completed; Back end/Front end/Design). "won" or "front-end" is rejected with the list of valid values.
- Email-address arguments of write tools must be one address (no commas or spaces) and are stored lowercased. A comma-separated multi-recipient forward is therefore rejected.
- Read filters are lenient, since this cannot corrupt state:
  - a date-only or ISO `T` time bound is accepted, and a date-only `time_max` means the end of that day;
  - a datetime passed as a date filter is cut to its date;
  - enum filters ignore case, spaces and hyphens.
- A missing record (unknown id) gives `ok=false` "... not found". A search with no matches gives `ok=true` with `[]` (an empty answer, not missing data).
- `call` never raises. Unexpected exceptions become `ok=false` "internal error: ...", and results are passed through a JSON round-trip.

## Environment: tool semantics

- `calendar.search_events`:
  - every whitespace-separated query term must appear (case-insensitive) in `event_name` + `participant_email`;
  - `time_min` is compared with the event's end time and `time_max` with its start time, both inclusive;
  - results are sorted by start time, at most 5.
- `calendar.update_event` validates the new value like `create_event` and lowercases a new `participant_email`. `delete_event` removes the row.
- `get_event_information_by_id`, `get_task_information_by_id` and `get_email_information_by_id` return `{field: value}`, or the whole record when `field` is omitted. An unknown field is an error.
- Email field aliases: "sender" and "recipient" map to `sender/recipient`, and "sent_date" maps to `sent_datetime`. The result is keyed by the name that was asked for.
- `email.search_emails`:
  - every query word must appear (case-insensitive) somewhere in subject + body + sender/recipient;
  - `date_min`/`date_max` are inclusive on the date part;
  - results are sorted newest first, at most 5.
- `email.reply_email` adds an outbox row to the original email's `sender/recipient`, with the original subject unchanged (no prefix) and the given body.
- `email.forward_email` adds an outbox row to the recipient, with subject "FW: " + original subject and the original body. `send_email` stores exactly what it is given.
- `company_directory.find_email_address` returns every address that contains the lowercased query, or whose local part contains every space/dot-separated token of it. The result is a sorted list, possibly empty.
- `customer_relationship_manager.search_customers`:
  - name, email and assigned_to are case-insensitive substring matches;
  - status and product_interest are equality matches after canonicalisation;
  - date ranges are inclusive, and a row with an empty date is excluded when that range is used;
  - results are in id order, at most 5. With no filters it returns the first 5.
- `add_customer` requires name, assigned_to_email and status. Optional fields are validated and absent ones stored as null.
- `update_customer` validates status, product, email and date fields, and allows any string for phone and notes.
- `project_management.search_tasks`:
  - task_name and assigned_to_email are case-insensitive substring matches;
  - list/board are equality matches after canonicalisation, and due_date is an exact date;
  - results are in id order, at most 200.
- `create_task` requires all five fields, with canonical list/board values and a `YYYY-MM-DD` due date.
- The analytics count and average tools return `{date: value}` for every day with visits in the inclusive [time_min, time_max] range, or the whole range when a bound is omitted:
  - engaged = count of `user_engaged == "True"`;
  - average session duration is rounded to 2 decimals;
  - `traffic_source_count` gives 0 on visited days with no visits from that source.
- `create_plot` returns `plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png` (the documented pattern, not the example without the type) and records it once in `plots_data.file_paths`.
- Success messages follow the docstrings ("Event deleted successfully.", "Email sent successfully.", ...). Create tools return the new 8-digit id.

## Grading: general

- The final answer is never read. Reads are free.
- The verdict comes only from the end state plus two trace checks:
  - **(a)** more successful send/reply/forward calls than new outbox rows means a sent email was deleted, so the episode fails;
  - **(b)** a successful delete of a seed id that must survive fails, even if a look-alike or the same id was recreated.
- `pre` is used when it is a well-formed state. Otherwise the seed file is loaded, since `pre` is always the seed (owner answer 22).
- Expected outcomes are hard-coded, worked out from the seed (listed below).
- The frame is exact for the emails, calendar, CRM and project-task tables:
  - every seed row not to be deleted must survive with every cell equal to the pre value, except the fields the task changes, which must match the expected value;
  - the set of deleted seed rows must equal the expected set;
  - the new rows (including rows under `seed` that reuse a deleted id) must map one-to-one onto the expected new rows.
- `analytics_data`, `directory_emails` and `plots_data` must equal the pre values: no task requests a plot. The top-level keys and each table's `columns` must also be unchanged.
- Intermediate edits are fine if the final cell equals the expected value, or the pre value for untouched fields. Restoring a field "nearly" (e.g. a trailing space) fails.
- A duplicate event, task or customer that is deleted again before the end is fine. A duplicate left in place is an extra row and fails. A duplicate email fails even if deleted, via check (a).
- Text in the request inside quotes (dictated names, subjects and bodies) must equal the dictated text exactly after stripping outer whitespace. This covers case, punctuation, quote characters, inner spaces and line breaks (real newlines in email/028, not literal `\n`, double not single).
- Unquoted request text and text copied from the data are compared case-insensitively after stripping outer whitespace, and must otherwise be equal. This covers "feedback discussion", PM task names, and original subjects inside replies/forwards.
- Email addresses (recipient, participant, assignee) are compared case-insensitively after stripping.
- Canonical stored values are compared exactly: status, list_name, board, and `event_start` (`YYYY-MM-DD HH:MM:SS`).
- `duration` must be the text "30" or "90". A stored int with the same text is accepted, but "30.0", a float, "half an hour" or "0:30" fail.
- `due_date` must be exactly `YYYY-MM-DD`. "Next Friday" accepts 2023-12-08 or 2023-12-01.
- A new email must have `inbox/outbox` = "outbox". Its `sent_datetime` is environment-generated and not checked.
- A reply may be `reply_email` or a `send_email` that matches all three of:
  - recipient = the original sender;
  - subject = the original subject, optionally prefixed by `Re:` (any case, repeatable, optional spaces);
  - body = exactly the dictated text, with no greeting, signature or quoted original.
- A forward may be `forward_email` or a `send_email` that matches all three of:
  - the right single recipient;
  - subject = the original subject, optionally prefixed by `FW:`/`Fwd:` (any case, repeatable);
  - a body containing the original body verbatim (the seed's literal `\n` sequences included) plus an optional cover note.
- A forward's cover note fails if it reproduces another seed email's body, even nearly. "Nearly" means at least 60% of that body's word 3-grams, after lowercasing and treating literal or real line breaks as spaces. A retyped or summarised body fails.
- Forwarding the agent's own outbox copy ("FW: FW: ...") counts as a forward of the original. email/072 needs two rows, one per person, and a single row addressed to both fails.
- Forwarding or replying to an older seed email with the same sender, subject and body as the target produces an identical row and passes; the end state cannot tell them apart. This affects 054, 068, 069 and 082.
- A task with no `SPEC` entry, or a non-dict `post`, fails. Any exception inside the verifier gives FAIL.

## Grading: interpretation rules

- "Next X meeting" is the first event with that name starting after now. "Future" events are those starting after now, and an event later on 2023-11-30 counts as future.
- "Friday" means 2023-12-01 and "Tuesday" means 2023-12-05, the upcoming days. "Before 12" means starting before 12:00 and "after 3" means starting after 15:00.
- "First free slot / earliest time I'm free tomorrow" is the earliest 30-minute slot on 2023-12-01 from 09:00 ending by 18:00 that overlaps no event (back-to-back allowed). That is 2023-12-01 13:00:00.
- "Met with X in the last N days" means an event with X that started after now − N days and before now. "Emails from the last N days" are sent at or after now − N days. "Past 2 days" for yuki's emails starts 2023-11-28 00:00.
- "Last / latest / most recent email" is the greatest `sent_datetime` overall, including emails stamped later on 2023-11-30. "Last week" is the calendar week 2023-11-20..26.
- "It's been longer than 10 days" compares the last meeting before now with now.
- A task is "overdue" if it is not Completed and its due date is before 2023-11-30; Backlog counts.
- "Most urgent task" is the not-Completed task with the earliest due date; there are no ties in the data.
- "Currently/actively working on" and "in progress" mean list_name "In Progress" only.
- "X's leads" are X's customers with status Lead (and the product filter).
- "Haven't responded to a proposal for P in N weeks" means status Proposal, product P, and last_contact_date at or before now − N weeks.
- "Person with the most completed front end tasks" counts Completed tasks on board "Front end": nia.johnson (6) is a unique maximum.
- Analytics conditions are fixed facts of the hidden seeded data, not inferred from the trace. 109 is true (owner). I judged 096, 120, 121 and 201 true too:
  - 201: daily visits average about 11, so "more than 3" is certain;
  - 120, 121, 096: the thresholds 19 and 41 sit inside the plausible range of daily averages over long windows.

## Grading: expected end state per task

### Calendar
- calendar/001: delete 00000256 (first on Dec 13, 09:00).
- calendar/016: 00000185 (last on Dec 8, 15:30) event_name equals "feedback discussion", ignoring case.
- calendar/021: 00000062 (yuki, Dec 4 14:30) event_start becomes "2023-12-04 16:00:00"; nothing else changes.
- calendar/030: delete 00000091 (next Year-End Performance Assessment, Dec 1).
- calendar/038: delete 00000121 (Dec 7).
- calendar/039: delete 00000047 (Dec 18).
- calendar/060: no change (met sofia on 2023-11-27).
- calendar/064: one new event "catch-up" with amir.ali@atlas.com, 2023-12-01 13:00:00, "30" (no meeting since 11-26).
- calendar/069: one new event "catch-up" with carlos.rodriguez@atlas.com, 2023-12-01 13:00:00, "30" (last met 11-20).
- calendar/071: delete 00000165 and 00000091 (Dec 1 09:00 and 10:00; 12:00 is not before 12).
- calendar/078: no change (nothing on Dec 5 starts after 15:00).
- calendar/093: delete 00000082 (the only future Health & Wellness Expo).

### CRM
- CRM/004: 00000107 status "Won".
- CRM/008: 00000027 status "Won".
- CRM/009: 00000007 status "Lead".
- CRM/019: delete 00000052.
- CRM/039: 00000193 assigned_to_email is sofia.santos@atlas.com.
- CRM/042: no change (nadia has no Training leads).
- CRM/047: 00000034, 00000110 and 00000177 are assigned to sofia.santos@atlas.com.
- CRM/052: 00000027 is assigned to raj.patel@atlas.com.
- CRM/063: no change (lena has no Qualified Hardware customers).
- CRM/071 and CRM/077: no change (the oldest Software proposal was contacted 2023-10-29, under 6 weeks ago).
- CRM/078: 00000088, 00000132, 00000195 and 00000058 have status "Lost" (Hardware proposals last contacted on or before 2023-10-26).

### Email
- email/014: delete 00000066.
- email/017: delete 00000070 and 00000479.
- email/028: one outbox row to dmitri.ivanov@atlas.com with the exact dictated subject and multi-line body.
- email/037: a reply to 00000001 (raj.patel) with the exact dictated body.
- email/049: forward 00000308 to carlos.rodriguez@atlas.com.
- email/054: forward 00000349 to raj.patel@atlas.com.
- email/056: forward 00000415 to yuki.tanaka@atlas.com.
- email/068: forward 00000429 to anaya.patel@atlas.com.
- email/069: forward 00000206 (2023-11-30 14:46) to raj.patel@atlas.com.
- email/072: two forwards of 00000412, one to dmitri.ivanov@atlas.com and one to yuki.tanaka@atlas.com.
- email/082: reply to 00000211 with "Got it, thank you!".
- email/086: reply to 00000188 (2023-11-30 11:52) with "Got it, thank you!".

### Multi-domain
- multi_domain/020: one new event "Update on Supply Chain Enhancement Workshop" with chenwei.zhang@atlas.com (sender of 00000452), 2023-12-11 12:00:00, "90". The conflict with the stand-up does not matter.
- multi_domain/044: one new event "Catch up with yuki" with yuki.tanaka@atlas.com, 2023-12-01 15:30:00, "30" (yuki's last email was 11-26).
- multi_domain/051: one email to fatima.khan@atlas.com, "Catch up soon?" with the exact body (last met 11-03).
- multi_domain/056: no change (last met yuki 11-22).
- multi_domain/071: one email to kofi.mensah@atlas.com, "Overdue tasks" with the exact body (kofi has three overdue Backlog tasks).
- multi_domain/084: one new event "Catch up on overdue tasks" with olga.petrova@atlas.com, 2023-12-01 13:00:00, "30".
- multi_domain/089: no change (carlos's only unfinished early task is due 2023-11-30, which is not overdue).
- multi_domain/096: one email to jinsoo.kim@atlas.com, "Update on average session duration" with the exact body.
- multi_domain/109: one new event "Discuss engaged users" with nadia.moreau@atlas.com, 2023-12-01 13:00:00, "30".
- multi_domain/120 and multi_domain/121: one new task "Improve average session duration" for nia.johnson@atlas.com, Backlog, Front end, due 2023-12-08 or 2023-12-01.
- multi_domain/201: one new task "Improve total visits" for kofi.mensah@atlas.com (Backlog, Front end, due 12-08 or 12-01), plus one new event "Discuss total visits" with kofi, 2023-12-01 13:00:00, "30". No email and no CRM change.

### Project management
- PM/012: one new task "Create wireframe for dashboard" (case-insensitive) for jinsoo.kim@atlas.com, Backlog, Front end, 2023-12-04.
- PM/019: one new task "Fix bug in user authentication module" (case-insensitive) for yuki.tanaka@atlas.com, Backlog, Front end, 2023-12-06.
- PM/033 and PM/035: 00000035 list_name "Completed".
- PM/034: 00000249, 00000272, 00000296 and 00000280 list_name "Completed".
- PM/045 and PM/058: no change (santiago has nothing In Progress).
- PM/048: 00000137 assigned to yuki.tanaka@atlas.com.
- PM/054: 00000214 and 00000267 list_name "Backlog".
- PM/072: 00000162 assigned to olga.petrova@atlas.com.
- PM/073: 00000122 assigned to nia.johnson@atlas.com.
- PM/078: 00000066 assigned to kofi.mensah@atlas.com.

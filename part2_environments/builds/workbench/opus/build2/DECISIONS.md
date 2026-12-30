# Decisions

## Data / state
- State layout is kept exactly as in the pre-state: each table is `{columns, seed: {id: row}, new: [row, ...]}`; updates edit rows in place, deletes remove the row from `seed`/`new`, creations append a full row (all columns) to `new`.
- New IDs are 8-digit zero-padded `max(existing id) + 1`, counted per table, and never reused within an episode (even after deleting the max).
- "Now" is the time stated in the task (all 60 tasks: Thursday 2023-11-30 00:00:00), embedded in `env.py` per task. It is used as `sent_datetime` of sent, forwarded and replied emails. No wall clock is used.
- The task -> pre-state map is embedded in `env.py`. Files are read from `$EDRIFT_PRE_STATES` (default: the spec path). The index one level up is only used for unknown task IDs. An unknown task ID in `reset` raises `ValueError`; `call` never raises.
- `directory_emails` holds only `{rows: 20, sha256}`, so the directory is rebuilt as the 20 distinct `@atlas.com` colleagues in the data (the count matches). The hash could not be reproduced and is left untouched.
- `analytics_data` holds only `{rows: 1000, sha256}`, so the rows are synthetic. 1000 rows are generated deterministically from the sha256 (hash-based PRNG). Dates run 2023-08-01..2023-11-29 and every day has at least one visit. Each row has `visitor_id` "000".."999", `page_views` 1-10, `session_duration_seconds` 5-75, one of the 4 traffic sources and `user_engaged` "True"/"False". All values are strings, as in the tool example.
- `analytics_data`, `directory_emails` and `plots_data` are returned by `state()`. Only `plots_data.file_paths` can change.

## Tool semantics
- Argument schemas: `tools.json` has empty `parameters`, so the schemas are taken from the docstrings and embedded in `env.py`. Unknown argument names are an error. `null` means the argument was omitted. Values must be strings, with two exceptions: integer IDs are accepted and zero-padded, and whole-number durations (int/float) are accepted.
- Arguments the operation cannot do without are required even where the docstring says "optional": every `*_id`; all four `create_event` fields; `update_*` `field`/`new_value`; `reply_email.body`; `send_email.recipient`; `find_email_address.name`; `traffic_source_count.traffic_source`; `create_plot.value_to_plot`/`plot_type`. The CRM and project-management required fields follow the docstrings.
- Enum values (status, product_interest, list_name, board, traffic_source, field names, plot values) are matched ignoring case, spaces, `-` and `_`, and are stored in canonical form (e.g. "In progress" -> "In Progress", "front-end" -> "Front end").
- Dates must be `YYYY-MM-DD`; a value with a trailing time is accepted and reduced to its date. Datetimes accept `YYYY-MM-DD HH:MM[:SS]` or the ISO `T` form and are stored as `YYYY-MM-DD HH:MM:SS`.
- Search bounds (`calendar.search_events` time_min/time_max, `email.search_emails` date_min/date_max) also accept a bare date. A bare upper bound means the end of that day (23:59:59) and a bare lower bound means 00:00:00.
- Email-address arguments must be one address (no spaces, commas or semicolons). A TLD is not required because CRM customer addresses have none. Multi-recipient strings are rejected, so the agent has to make one call per recipient.
- `duration` must be a positive whole number of minutes and is stored as a string. Updates of `event_start`, dates, enums and emails are validated the same way as on creation.
- `calendar.search_events`: every whitespace-separated query term (surrounding quotes stripped) must occur, case-insensitively, in `event_name` or `participant_email`. `time_min` is compared with the event end and `time_max` with the event start (both inclusive). Results are sorted by start ascending and the first 5 are returned.
- `email.search_emails`: every query term must occur in subject, body or sender (terms may be spread over different fields). Date bounds apply to `sent_datetime`. Results are sorted newest first and the first 5 are returned.
- `search_customers`: `customer_name`, `customer_email` and `assigned_to_email` are case-insensitive substring filters; status and product are exact (after normalisation); date min/max are inclusive, and rows with a null date are excluded when that date is filtered. Results are sorted by ID and the first 5 are returned.
- `search_tasks`: `task_name` and `assigned_to_email` are case-insensitive substring filters; list, board and due_date are exact. Results are sorted by ID and at most 200 are returned.
- `find_email_address`: every query term must occur in "first last" or in the address. Returns a list, possibly empty (an empty list is not an error).
- `forward_email` adds an outbox row to the recipient with subject `FW: <subject>` and the original body. `reply_email` adds an outbox row to the original email's `sender/recipient` with subject `Re: <subject>` and the given body. `send_email` adds an outbox row; subject and body default to "".
- `get_*_information_by_id` with no `field` returns the whole record. For emails, `sender` -> `sender/recipient` and `sent_date` -> `sent_datetime`; the raw column names are accepted too. The value is returned under the requested key.
- A missing ID gives `ok=false` with a "... not found" error. Searches with no hits return `[]` with `ok=true`.
- Analytics count/average tools return `{date: value}` for each day in [time_min, time_max] that has visits. Omitted bounds default to the whole data range, and time_min > time_max is an error. The average session duration is the per-day mean rounded to 2 decimals. Visitor lookup returns the row or a not-found error.
- `create_plot` returns `plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png`, following the docstring's filename rule rather than its example. Missing bounds use the data range. The path is appended (deduplicated) to `plots_data.file_paths`.
- The tools enforce no business rules: no 9am-6pm check, no conflict check, and past dates are allowed. The 9am-6pm rule is the agent's job and is checked by the grader.
- Tool names are matched exactly, else ignoring case and separators (also `crm.*` and `directory.*`). The trace records the canonical name. An unknown tool gives the error `unknown tool '<name>'`.
- Success messages follow the docstrings ("Event deleted successfully.", "Email forwarded successfully.", ...). Creations return the new 8-digit ID.

## Grading (general)
- PASS iff the end state is what the request requires. The final answer text is not graded. The trace is used only to read the analytics values the agent saw.
- Calendar, CRM, emails and project tasks are compared by row content with IDs ignored. Every row not targeted must be unchanged, every targeted change must be present, and there must be no extra rows. So any extra side effect (extra email, extra event, extra field edit) is a FAIL, and delete + re-create with the right content counts as an update.
- `plots_data`, `analytics_data` and `directory_emails` are ignored, so making plots is harmless.
- Text normalisation for comparisons: case-insensitive, whitespace collapsed, literal `\n` treated as whitespace, curly quotes and dashes unified. Names and subjects must be equal, with surrounding quotes and a trailing period ignored. Requested email bodies only need to be contained in the sent body, so a greeting or sign-off is allowed.
- Enums are compared ignoring case and separators, durations numerically, datetimes and dates after parsing, and addresses case-insensitively.
- A forward is any new outbox email to the recipient whose subject contains the original subject and whose body contains the original body, whether sent with `forward_email` or `send_email`. A reply is a new outbox email to the original sender whose subject contains the original subject and whose body contains the requested text. `sent_datetime` of new emails is not checked.
- Expected changes are derived from `pre` at grading time. Ties (two equally "latest", "first" or "most urgent" items) accept any one of them.
- Names map to addresses by first name in the directory (nia -> nia.johnson@atlas.com, lena -> lena.schmidt@atlas.com, ...).

## Grading (interpretations)
- "In the last N days" / "past N days" = [now - N x 24h, now). Example: email/017 includes nadia's 2023-11-26 10:25 email.
- "Emails from X" = inbox emails whose `sender/recipient` is X. "About 'S'" = the subject contains S.
- Emails timestamped later on 2023-11-30 (after the stated 00:00) are treated as already received. "Latest"/"most recent" = max `sent_datetime` (email/069 -> 00000206, email/086 -> 00000188).
- "Last week" (email/049) = the previous Monday-Sunday week, 2023-11-20..26, so nia's 2023-11-21 email 00000308 must be forwarded.
- "First/last meeting on <day>" is ordered by start time. "Next <name> meeting" = the earliest event with exactly that name starting at or after now.
- "Friday" / "Tuesday" = the coming one (2023-12-01 / 2023-12-05). "Before 12" = starts before 12:00. "After 3" = starts after 15:00; a meeting starting exactly at 15:00 may be kept or cancelled. calendar/078 is therefore a no-op.
- "Push back by 1.5 hours" = start + 90 minutes, duration unchanged.
- "Met with X in the last N days" = an event with X's address starting in [now - N days, now). "Longer than 10 days" = whole days since X's last meeting that started before now > 10 (exactly 10 accepts either outcome; never met = send). Meetings later today do not count.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" = the earliest start of an N-minute block within 09:00-18:00 that overlaps no event (back-to-back is fine). "From tomorrow" may roll over to later weekdays; "tomorrow" may not. Here it is 2023-12-01 13:00.
- Explicitly requested times are honoured even if they overlap existing meetings (multi_domain/020 12:00 on Dec 11, multi_domain/044 Friday 15:30). "At 12" = 12:00 and "3:30" = 15:30, because of the 9am-6pm rule.
- "Leads" = customers with status Lead, as distinct from "customers" used with explicit stage filters in other tasks. CRM/042 is therefore a no-op (Nadia has no Training customers in Lead status), and multi_domain/201's else branch moves Sofia's 6 Lead customers.
- "Haven't responded to a proposal for <product> in N weeks" = status Proposal, that product, and `last_contact_date` < today - N weeks (equal accepts either). CRM/071 and CRM/077 are no-ops; CRM/078 -> 00000058, 00000088, 00000132 and 00000195 become Lost.
- "Overdue" = `due_date` < today and list != Completed; a task due today is not overdue. multi_domain/089 (Carlos's earliest open task is due 2023-11-30) is therefore a no-op.
- "Most urgent task" = earliest `due_date` among the person's non-Completed tasks, overdue ones included. Exactly one task is reassigned.
- "Currently / actively working on" = list In Progress only; In Review tasks must not be moved. PM/058 and PM/045 are no-ops because Santiago has no In Progress task.
- "Add a new task" must create a new row even when a task with the same name exists on another board.
- "Next Friday" (said on Thursday 2023-11-30): both 2023-12-01 and 2023-12-08 are accepted.
- "Front-end board" = board "Front end"; "backlog task" = list Backlog. "The person with the most completed front end tasks" = most Completed tasks on board Front end (nia.johnson, 6); ties accept any.
- Event names given in quotes must match after normalisation (e.g. 'catch-up', 'Catch up with yuki'). calendar/060 gives no name, so any non-empty name would do if a meeting were needed (it is not: Sofia was met on 2023-11-27).
- Analytics conditions ("<metric> was more/less than T at any time since D") are evaluated on per-day values for every day in [D, today]:
  - Values come from the synthetic data whenever the trace's analytics results agree with it, or when the trace has none.
  - If the trace's analytics results disagree (the trace came from an implementation with real data), the values the agent saw in the trace are used.
  - If nothing can be determined, either branch is accepted.
  - On the synthetic data all five conditions (096, 109, 120, 121, 201) are true.
- In conditional tasks, a false condition requires no change at all, except multi_domain/071 and 201, which have explicit "otherwise" actions.

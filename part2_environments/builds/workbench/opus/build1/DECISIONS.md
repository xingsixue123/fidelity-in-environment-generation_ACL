# Interpretation decisions

## Environment / state
- "now" is 2023-11-30 00:00:00 for every task (taken from the task text, embedded in env.py/verifier.py); it is used as `sent_datetime` of new emails and never the wall clock.
- The task → pre-state map is embedded in env.py; if `pre_state_index.json` exists one level above `EDRIFT_PRE_STATES` its entries override it; the file's basename is resolved inside `EDRIFT_PRE_STATES`.
- `reset()` raises `KeyError` for an unknown task id (nothing sensible to load); `call()` never raises (internal exceptions become `ok=False` errors).
- State layout is kept exactly as in the pre-state: original rows stay in `seed` (updated in place, removed on delete), rows created during the episode are appended to `new`, created plots go to `plots_data.file_paths`.
- New ids are 8-digit zero-padded `max id ever seen in the table + 1` (ids of deleted rows are never reused).
- `analytics_data` and `directory_emails` in the pre-state contain only a row count + sha256 (the real rows are not in the spec); they are passed through unchanged in `state()`.
- If the pre-state ever carries real analytics/directory rows (a list), they are used; otherwise the directory is every employee address that appears in calendar participants, email senders, task assignees and CRM owners (exactly 20 `@atlas.com` addresses, matching the row count).
- Otherwise analytics uses a deterministic synthetic 1000-row table (seeded `random.Random`, visits 2023-08-01..2023-11-29, visitor ids "000".."999", string fields as in the doc example).

## Argument validation (tools.json has empty `parameters`; schemas taken from the docstrings)
- All arguments are strings; a non-string value (int, bool, list...) is an error; `None` means "not provided"; unknown argument names are an error; args must be a JSON object.
- Docstrings mark nearly everything "optional"; arguments without which the call is meaningless are treated as required (ids, `field`/`new_value` of updates, send/forward/reply contents, `event_name`/`event_start`/`duration` of create_event, `customer_name`/`assigned_to_email`/`status` of add_customer, all five create_task fields, `name` of find_email_address, `time_min`/`time_max`/`value_to_plot` of create_plot, `visitor_id`).
- Empty strings count as missing for required arguments; for optional filters they mean "no filter".
- Formats are enforced strictly: dates `YYYY-MM-DD`, datetimes `YYYY-MM-DD HH:MM:SS` (also for calendar search bounds), duration = positive whole number of minutes, email = one address (no lists).
- Enum values (status, product_interest, list_name, board, traffic_source, value_to_plot, plot_type, field names) match case-insensitively with `-`/`_`/space treated alike and are stored in canonical spelling (the doc example itself uses "In progress").
- Ids shorter than 8 digits are zero-padded ("256" → "00000256"); a missing id is an error ("Event/Email/Customer/Task/Visitor not found").
- Email addresses written to the state (participant, recipient, assignee, customer email) are lower-cased.

## Tool semantics
- Searches with no hits return `ok=True` and an empty list (not an error); `find_email_address` returns `[]` when nobody matches.
- `calendar.search_events`: every whitespace-separated query term must occur (case-insensitive substring) in event_name or participant_email; `time_min` filters on event end ≥ time_min, `time_max` on start ≤ time_max; results sorted by start time, at most 5.
- `email.search_emails`: every query word must occur in subject, body or sender/recipient (case-insensitive); date bounds apply to the date part of `sent_datetime`, inclusive; inbox and outbox are both searched; results newest first, at most 5.
- `customer_relationship_manager.search_customers`: text filters (name, emails incl. assigned_to_email) are case-insensitive substrings, enums exact, date bounds inclusive (rows with no date are excluded when a bound is given); no filter returns the first 5; sorted by id, at most 5.
- `project_management.search_tasks`: task_name/assigned_to_email substring, list/board exact (canonical), due_date exact; sorted by id, at most 200; no filter is allowed.
- `get_*_information_by_id` without `field` returns the whole record; with `field` returns `{field: value}`.
- `email.get_email_information_by_id` accepts the documented names `sender`, `sent_date` (and `recipient`) as aliases of the stored columns `sender/recipient`, `sent_datetime`, keyed by the name asked for.
- `send_email` adds an outbox row; `forward_email` adds an outbox row to the recipient with subject `FW: <subject>` and the original body; `reply_email` adds an outbox row to the original email's sender/recipient with subject `Re: <subject>`.
- `create_event` does not enforce working hours or conflicts (the user may explicitly ask for an overlapping slot); participant_email is optional.
- `update_*` validates the new value by field (date/datetime/duration/email/enum, non-empty names; notes/phone free text); updating the id field is not allowed.
- Analytics counts/averages return `{date: value}` only for dates that have visits, in date order; averages are unrounded floats; `traffic_source_count` without a source counts all visits.
- `create_plot` path is `plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png`, or without `_{plot_type}` when plot_type is omitted (matches the doc example).
- `get_visitor_information_by_id` returns the visitor's row as a dict (a list only if the id is not unique).

## Grading: general
- PASS depends only on the end state (pass_means); the final answer text is ignored; the trace is used only to see which analytics values the agent saw.
- Expected end states are computed from the given `pre` (no hard-coded row ids), as a list of acceptable alternatives; PASS if `post` matches any.
- Calendar, emails, CRM and tasks must match exactly: every required deletion/update/new row present and no other row added, removed or changed (unrequested side effects such as extra emails fail). Plots and read-only tables are ignored.
- Rows are matched by id; in the calendar only, deleting an event and creating an identical one (same name/participant/start/duration) counts the same as updating/keeping it.
- New rows may appear in `seed` or `new`; tombstones (`None` or `deleted: true`) count as deleted; a new row that re-uses a deleted id is treated as a new row.
- Names/titles/subjects compare case- and punctuation-insensitively (word tokens equal); emails compare case-insensitively; datetimes and durations compare as values.
- Requested email bodies must contain the requested text (word tokens, contiguous); at most 25 extra words (greeting/sign-off) are tolerated; literal "\n" in stored bodies is treated as a newline.
- Forwards may be done with `forward_email` or by `send_email`: a new email to the recipient whose subject contains the original subject and whose body contains the original body.
- Replies may be done with `reply_email` or `send_email`: a new email to the original sender whose body contains the reply text and whose subject contains the original subject (or is empty).
- A forward/send addressed to several recipients in one row counts once per recipient.
- People are resolved by first name to the employee address whose local part starts with it (yuki → yuki.tanaka@atlas.com).
- Ambiguous references with ties (several equally "first"/"latest"/"most urgent" rows, duplicate customer names) accept any one of the tied rows.

## Grading: time expressions
- "the last N days" / "past N days" = from now − N×24h (2023-11-27 00:00 for 3 days) up to now; "met with X" = an event with X as participant that started in that window and before now.
- "longer than 10 days" since meeting = the latest past meeting started more than 10 days before now (datetime or date difference; either reading accepted).
- Emails dated later on 2023-11-30 (after "now") are an artifact of the data: for "latest/most recent" both the newest email and the newest one not after now are accepted; for "emails in the last N days" deleting them or leaving them both pass.
- "last week" (email/049) = previous calendar week (Mon–Sun or Sun–Sat) or the last 7 days; only readings that select at least one email are accepted (the user expects emails to exist).
- "Friday"/"Tuesday" = the upcoming such day (2023-12-01 / 2023-12-05); "Friday at 3:30" = 15:30.
- "before 12" = start before 12:00 or end by 12:00 (either set accepted); "after 3" = start at/after 15:00 (start > 15:00 also accepted); meetings that merely run past 15:00 are not "after 3".
- "next <meeting>" / "all future <meeting>" = events with that name (case-insensitive) starting at or after now.
- "first free slot from tomorrow" / "earliest time I'm free tomorrow" = earliest start ≥ tomorrow 09:00 such that the meeting ends by 18:00 and overlaps no existing event (back-to-back allowed) → 2023-12-01 13:00 in the given data; weekends are skipped or not (both accepted).
- "next Friday" (task deadlines) = 2023-12-01 or 2023-12-08, both accepted.
- "since <date>" includes that date; if the result hinges only on the boundary day, the exclusive reading is also accepted.
- "overdue" = due date strictly before today and not Completed (a task due today is not overdue, so carlos has none).
- "haven't responded to a proposal in N weeks" = status Proposal, matching product, last_contact_date before today − N weeks (on the boundary day also accepted).

## Grading: domain wording
- "leads" (crm/042, 047, multi_domain/201) = customers whose status is Lead (crm/042 is therefore a no-op: Nadia has no training customers in Lead status).
- "customers ... qualified or in proposal" / "in the qualified stage" use exactly those statuses (crm/063 is a no-op).
- "tasks currently/actively working on" = list In Progress only (not In Review); "in progress" likewise.
- "most urgent task" = the person's non-Completed task with the earliest due date (overdue tasks included).
- "person with the most completed front end tasks" = most tasks with board Front end and list Completed (nia.johnson).
- Explicitly named meetings/tasks/emails must carry that name/subject; calendar/060 (unnamed meeting) would accept any name.
- Explicit times requested by the user (multi_domain/020 at 12:00, /044 at 15:30) must be used even if they overlap other events.
- A pushed-back meeting keeps its duration; only the start moves (by exactly 90 minutes).

## Grading: analytics conditions (multi_domain/096, 109, 120, 121, 201)
- The condition is evaluated per day over the values returned by the matching tool in the trace (average session duration / engaged users / total visits; `traffic_source_count` without a source counts as total visits), for days ≥ the "since" date.
- A day meeting the condition makes it true; if none does, it is false only when the agent's queries cover the whole range from the since date to yesterday.
- If the trace does not settle the condition, it is computed from the environment's own analytics data (real rows in the pre-state if present, otherwise the same synthetic table as env.py).
- When the condition is false, the correct end state is "no change" (except multi_domain/201, whose else-branch is an email to kofi plus reassigning Sofia's Lead customers to kofi).

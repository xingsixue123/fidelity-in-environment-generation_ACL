# Decisions

## Environment and tool semantics

- Pre-states are loaded from `EDRIFT_PRE_STATES`, with the task map read from `pre_state_index.json` one level above (falling back to `state_000.json` if no map entry exists).
- The current time is fixed at `2023-11-30 00:00:00`, as given in every task prompt; no wall-clock time is used.
- New calendar events, customers, tasks, and emails are stored in each domain's `new` list without their generated id, matching the pre/post state shape; operations can still address them by the id returned by the creating call.
- Generated ids are eight-digit zero-padded values equal to one plus the largest existing id in that domain at creation time (deletions can therefore make an id reusable).
- Calendar events, CRM records, and project tasks keep string values as supplied; email-address fields are stored lowercased.
- Status, product-interest, task-list, and board values are validated case-insensitively and stored in canonical capitalization (`Won`, `In Progress`, `Front end`, etc.); hyphen/space variants of board names are accepted.
- Date-only arguments must be valid `YYYY-MM-DD`; calendar event datetimes must be valid `YYYY-MM-DD HH:MM:SS` (an ISO `T` separator is rejected).
- Durations are validated as positive numbers and stored as strings (integral values without a decimal suffix).
- Query and get tools return JSON-encoded text (strict JSON, `null` for missing scalar values); mutation tools return plain confirmation/error text.
- Unknown tools return `ok=False`, `result=None`, and `error="unknown tool '<name>'"`; malformed/missing arguments, invalid enum values, and missing records return `ok=False` with an explanatory `error`.
- `calendar.search_events` matches all query words against the combined event name and participant email, applies `time_min` inclusively to event end time and `time_max` inclusively to event start time, sorts by start time, and returns at most five events.
- `calendar.get_event_information_by_id` returns a single-key object when `field` is supplied and the full event object otherwise.
- `customer_relationship_manager.search_customers` treats name/email filters as case-insensitive substrings, enums as case-insensitive exact values, assigned-email as exact, date bounds as inclusive, and returns at most five records.
- `email.search_emails` requires every query word to occur somewhere in subject, body, or sender/recipient, filters dates inclusively, sorts newest first, includes newly sent mail, and returns at most five emails.
- `email.reply_email` sends to the original counterpart with the original subject; `email.forward_email` prefixes the original subject with `FW: ` and copies the original body; both create outbox records timestamped as `{"$type": "Timestamp", "value": "2023-11-30 00:00:00"}`.
- New outbound emails receive internal sequential ids beginning after the largest existing email id, so a later `delete_email` can remove a just-sent message.
- `company_directory.find_email_address` matches case-insensitively against either the full directory email address or the derived full name and returns the fixed 20-address directory in its original order (so `"a"` matches all addresses containing `@atlas.com`).
- Because the supplied pre-state contains only row count and SHA-256 for analytics, `env.py` uses a deterministic 1,000-row synthetic dataset from 2023-08-01 to 2023-11-29 that reproduces the known `total_visits_count` values for 2023-11-20..2023-11-29 and the task condition thresholds; if embedded analytics rows exist in a pre-state they are used instead.
- Analytics range tools include zero-count dates across an explicit range, default omitted bounds to the dataset min/max, and return date-keyed objects.
- `analytics.traffic_source_count` with no source returns total visits; with a source it validates one of the four documented values.
- `analytics.create_plot` appends `plots/<provided components joined by underscores>.png` to `plots_data.file_paths`, omitting an unspecified plot type, and returns the path.
- `project_management.search_tasks` treats task-name as a case-insensitive word-substring filter, enums canonically, sorts by due date, and caps at 200; `update_task` returns the exact invalid-list message seen in reference traces.
- `customer_relationship_manager.add_customer` fills all nine non-id CRM fields, using `null` for omitted optional values.
- `Env.call` catches all exceptions and always returns the required five-key dictionary; calls before `reset` fail cleanly except that unknown tool names are always reported as unknown.

## Grading semantics

- `verifier.py` ignores the final answer text and judges the recorded tool trace plus the pre/post database states; unknown task ids and malformed inputs return `FAIL` without raising.
- Expected outcomes are derived from each task's wording and the pre-state rather than from example ids, except the five analytics-branch tasks whose data is not present: `multi_domain/096`, `109`, `120`, `121`, and `201` are graded on their true branch.
- "First/last event on a date" means earliest/latest start time on that date; "next named meeting" means earliest future start after 2023-11-30 00:00:00; "future" means start after that instant.
- "Last N days" for meetings uses prior events at or after `now - N days`; for emails it uses dates from `today - N days` through today inclusive.
- "Last week" for `email/049` is the previous Monday-through-Sunday calendar week (2023-11-20 through 2023-11-26), which selects the 2023-11-21 introductory-call email.
- "Most recent/latest email" means maximum `sent_datetime`, including messages timestamped later on the current date; subject lookups compare case-insensitively after whitespace normalization.
- "First free slot from tomorrow" searches working hours 09:00-18:00 starting 2023-12-01 at event endpoints, yielding 13:00-13:30 for all 30-minute tasks in this pre-state.
- "Friday" and "Tuesday" mean the next such weekday from Thursday 2023-11-30 (Dec 1 and Dec 5); "next Friday" for task deadlines means Dec 8.
- CRM "last 4 days" includes dates from 2023-11-26 through 2023-11-30; "in 6 weeks" means `last_contact_date < 2023-10-19`; "in 5 weeks" means `< 2023-10-26`.
- CRM "leads" means `status == Lead`; "remove" means delete the matching customer records; "qualified or in proposal" means either of those two statuses.
- An overdue task is one assigned to the person with `due_date < 2023-11-30` and `list_name != Completed`; the "most urgent" task is the earliest-due non-completed task.
- "Person with the most completed front end tasks" is computed over `board == Front end` and `list_name == Completed`; the unique maximum in this pre-state is Nia Johnson.
- Meeting/event/task/customer names are compared case-insensitively after whitespace normalization; email addresses and enum values are normalized; durations are compared numerically.
- Email subject and body text are compared case-sensitively after stripping outer whitespace and normalizing literal `\n`/line endings; event-start timestamps must remain in canonical space-separated format.
- Post-state grading requires every domain to equal the expected result exactly: no unintended record edits, creations, deletions, plots, analytics changes, or directory changes; new-record lists are compared as order-independent multisets ignoring embedded id fields.
- For reply tasks, either `reply_email` or an equivalent outbox `send_email` is accepted, with subject equal to the original or prefixed `Re:`; the body must match exactly after normalization.
- For forwarding tasks, subject may be the original subject or carry an `FW:`/`Fwd:` prefix, and the body may be the original body or include a forwarding preamble plus the original body, but duplicate copies and bodies quoting a different seed email are rejected.
- The trace is checked as well as the final state: failed calls and read-only calls are ignored, but every successful mutation must be on an expected target field/record (transient values on that same target field are allowed) or be a genuine no-op update, and extra creations/deletions/sends/plots fail even if later undone.
- Every required deletion, update, or creation must be evidenced by a matching successful call in the trace, so a correct-looking post-state with an empty or inconsistent trace fails.
- Multi-recipient forwarding must produce exactly one outbound message for each required recipient, in any order.

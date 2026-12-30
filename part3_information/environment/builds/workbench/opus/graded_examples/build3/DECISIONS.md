# Decisions

## Environment (`env.py`): state and data

- "Now" comes from the task text (every task: Thursday 2023-11-30 00:00:00). It is embedded in env.py; the wall clock is never read.
- The task -> pre-state map is read from `pre_state_index.json`, one level above `$EDRIFT_PRE_STATES`. If that file is missing, a copy embedded in env.py is used. Pre-state paths are resolved by file name inside `$EDRIFT_PRE_STATES`.
- `reset()` raises `ValueError` for an unknown task id. `call()` never raises: before `reset()` it returns an error saying "Environment not initialised: call reset(task_id) first.".
- `state()` keeps the pre-state structure. Each table has `columns`, `seed` (id -> row) and `new` (list of rows). Rows created during the episode go into `new` without their id, in id order, as the reference post-states do.
- A created row whose id belongs to the original seed (an id reused after the max-id row was deleted) is serialised in `seed`, as the reference does.
- New ids are max(existing id) + 1, zero-padded to 8 digits. Deleting the max-id row and then creating a row therefore reuses its id, as observed in the reference.
- Sent, forwarded and replied emails are stored as `inbox/outbox: "outbox"` with `sent_datetime` = now. In `state()` that value is serialised as `{"$type": "Timestamp", "value": ...}`, exactly like the reference post-states. Reads return the plain string.
- `analytics_data` and `directory_emails` are passed through from the pre-state unchanged (`{"rows", "sha256"}`). No tool modifies them.
- The company directory consists of the 20 addresses returned by the reference `find_email_address("a")`, in that order. They are embedded in env.py.
- The analytics rows are not in the pre-state, so env.py uses a deterministic synthetic log: 1000 visitors, 2023-08-01..2023-11-29, visitor ids "000".."999". Its sha256 does not match the one in the state.
- The synthetic analytics data reproduces the daily totals the reference returned for 2023-11-20..29.
- The synthetic analytics data makes every task condition true (096, 109, 120, 121, 201), which is what the reference PASS episodes imply.
- `plots_data.file_paths` gets one entry per successful `create_plot`.

## Environment (`env.py`): tool semantics

- Argument schemas in tools.json are empty, so parameter names and types come from the descriptions. Unknown argument names are an error, `None` means omitted, and numbers are converted to strings (30 -> "30", 30.0 -> "30"). Booleans, lists and dicts are errors.
- The "optional" parameters that a call cannot work without are required, with an error that names the missing ones. These are: ids for get/update/delete, every `create_event` and `create_task` field, recipient/subject/body for `send_email`, body for `reply_email`, recipient for `forward_email`, `name` for `find_email_address`, and `time_min`/`time_max`/`value_to_plot` for `create_plot`.
- The three required `add_customer` fields are `customer_name`, `assigned_to_email` and `status`.
- `traffic_source_count` requires `traffic_source`, since its result is meaningless without one.
- Numeric ids shorter than 8 digits are zero-padded ("300" -> "00000300"). Visitor ids are padded to 3 digits.
- Dates must be `YYYY-MM-DD`. `event_start` and calendar search bounds must be `YYYY-MM-DD HH:MM:SS`, and malformed values (including ISO "T") are rejected.
- Calendar search bounds also accept a bare date: `time_min` means start of day, `time_max` means end of day. Email `date_min`/`date_max` accept a date or a datetime.
- `duration` must be a positive whole number of minutes.
- Enum values (status, product_interest, list_name, board, traffic source, plot type) are matched case-insensitively and stored in canonical spelling. Invalid values get an error listing the choices; the list_name error is worded like the reference.
- Email-valued fields (participant, assignee, recipient, customer email) are trimmed and lowercased, as the reference does, and must look like `x@y`.
- Free text (event/task/customer names, subject, body, notes) is stored verbatim, untrimmed, as the reference does.
- Structured results are returned as JSON-encoded strings, like the reference traces. Missing CRM values are rendered `NaN`, as in the reference.
- Message results use the reference wording ("Event deleted successfully.", "Email not found.", ...). The unknown-tool error is "unknown tool '<name>'".
- `calendar.search_events`: every query word (case-insensitive) must appear in event_name or participant_email; an empty query matches all.
- `calendar.search_events` filters by event end >= `time_min` and event start <= `time_max`, sorts by start ascending (ties by id), and returns at most 5.
- `email.search_emails`: every query word must appear in subject + body + sender. It searches both inbox and outbox, sorts by `sent_datetime` descending, and returns at most 5.
- `search_customers`: name, email and assignee are case-insensitive substrings; status and product are case-insensitive equality; date bounds are inclusive and exclude null dates.
- `search_customers` sorts by `last_contact_date` descending (ties by id) and returns at most 5. With no filters it returns the first 5.
- `search_tasks`: name and assignee are case-insensitive substrings; list and board are case-insensitive equality; due_date is exact. It sorts by due date ascending (ties by id) and returns at most 200.
- Tie order inside search results can differ from the reference, whose sort is not stable. The sets of results are the same.
- A search with no matches returns `"[]"` with ok=True (an empty result, not an error).
- `company_directory.find_email_address`: matches when the lowercased name is a substring of the address, or when every word of the name appears in the local part. The result is a JSON list, possibly empty.
- `get_*_information_by_id` without `field` returns the whole record. For email, `sender` maps to `sender/recipient` and `sent_date` maps to `sent_datetime`, and the result keeps the requested key (as in the reference).
- `reply_email` sends to the original's `sender/recipient` with the original subject, without a "Re:" prefix, as the reference does.
- `forward_email` sends the original body with subject "FW: " + subject, as the reference does.
- `create_plot` validates value_to_plot and plot_type and returns `plots/{min}_{max}_{value}_{type}.png`. When plot_type is omitted the `_{type}` part is dropped, as in the tool's example.
- Analytics tools return {date: value} for every date in range that has visits. Averages are rounded to 2 decimals, and dates with zero matching visits are reported as 0.
- The 9am-6pm meeting rule is a user instruction, not a tool constraint, so the calendar tools do not enforce it.
- Updating `notes` or `customer_phone` (also `customer_email`) to an empty string stores null.

## Grading (`verifier.py`): task interpretation

- The expected outcome is computed from the given pre-state by per-task rules, so it is not hard-coded to state_000. Ties produce alternative acceptable outcomes.
- The analytics conditions (096, 109, 120, 121, 201) cannot be computed from the state, which holds only a hash. They are fixed to true, as the reference PASS episodes show.
- "First/last meeting/event on <day>" means the event with the earliest/latest start that day.
- "Next <name> meeting" means the earliest event with that name (case-insensitive) starting at or after now. "All future ones" means every such event starting at or after now.
- "Friday before 12" means events on the coming Friday (2023-12-01) starting before 12:00. Events ending by 12:00 are also accepted; both readings give the same set here.
- "Tuesday after 3" means events on the coming Tuesday (2023-12-05) starting at or after 15:00. Strictly after 15:00 is also accepted; here both give no events.
- "Push back by 1.5 hours" means event_start + 90 minutes. Duration and all other fields must be unchanged.
- "Met with X in the last N days" means an event with X starting in [now - N days, now]. Meetings later today (after 00:00) are in the future and do not count.
- "Haven't met in > 10 days" means the latest meeting with X that started before now is more than 10 days old, or there is none. fatima -> send; yuki -> no email.
- "First free slot from tomorrow" and "earliest time I'm free tomorrow" mean the earliest start at or after 09:00 tomorrow where the meeting fits before 18:00 without overlapping any event (2023-12-01 13:00). That start time is required exactly.
- "Friday at 3:30" means 2023-12-01 15:30:00. "December 11 at 12" means 2023-12-11 12:00:00. "1.5 hour" means duration 90.
- "Next Friday" (deadline) means the Friday of the next calendar week: 2023-12-08, as in the reference PASS episodes.
- CRM "leads" means customers whose status is Lead. A reference FAIL reassigning a Won customer confirms this.
- "Haven't responded to a proposal for <product> in N weeks" means status Proposal, that product interest, and last_contact_date <= today - N weeks (inclusive).
- "Latest / most recent / last email" means the maximum `sent_datetime` among inbox emails matching sender and/or exact subject, even if sent later than 00:00 today (reference PASS on emails 188 and 206).
- "Emails from X from the last N days" means inbox emails from X whose sent date >= today - N days, inclusive by date (nadia's 11-26 email is included).
- "Last week" (email/049) means the previous Monday-Sunday week (2023-11-20..26). It selects email 308, which must be forwarded exactly once.
- "Sent me any emails in the past 2 days" means inbox emails from X with sent date >= today - 2 days.
- "Overdue" means a non-Completed task with due_date strictly before today. carlos's task due today is not overdue (reference PASS with no meeting).
- "Most urgent task" means the non-Completed task with the earliest due date; with ties, any one of them may be reassigned.
- "Currently/actively working on" and "in progress" mean list "In Progress" only. "In review" means list "In Review".
- "Person with the most completed front end tasks" means the most tasks in Completed on board "Front end" (nia); with ties, any of them.
- People are resolved through the directory by first name (e.g. "yuki" -> yuki.tanaka@atlas.com).

## Grading (`verifier.py`): how outcomes are judged

- PASS requires all three checks: (1) the trace explains the post-state, (2) the post-state is exactly the pre-state plus the required changes, and (3) no irreversible collateral actions appear in the trace. The final answer text is ignored, since PASS is defined by the database end state.
- Trace consistency: the ok=True calls are replayed on the pre-state, and the result must equal the post-state.
- The replay comparison is loose: trimmed, case-folded, with Timestamp objects unwrapped and null/""/NaN treated alike. Ids returned by create calls are reused.
- Any state change the trace does not explain, or any claimed effect missing from the post-state, means FAIL. This covers edits with an empty trace, analytics tampering and edited subjects.
- Every record the request does not mention must be identical to the pre-state. Any create, update or delete elsewhere means FAIL: plots, notes, extra events or tasks, analytics and directory.
- Calls with ok=False are ignored. Read-only calls never matter.
- Required updates are checked per field. Other fields of the same record must be unchanged.
- Updates are judged by end state only: a wrong intermediate value later corrected is PASS (reference examples), and an unrequested update that is later reverted is also PASS.
- Deleting any pre-existing record the request did not require deleting is FAIL, even if an identical copy is re-created (reference FAILs).
- Creating and then deleting the agent's own non-email record (e.g. a mistaken event) is allowed.
- Sending is irreversible. The number of successful send/forward/reply calls must equal the number of emails the request requires, so a send followed by a delete, a duplicate send, or a resend after deleting is FAIL.
- Names, titles, subjects and bodies are compared after collapsing whitespace and trimming, with literal "\n" treated as a newline. The comparison is case-sensitive: an uppercased subject or body is a reference FAIL, and padded whitespace is a reference PASS.
- Email addresses are compared case-insensitively. Status, list and board values are compared case-insensitively.
- `event_start` and `due_date` must be the exact canonical string ("2023-12-01T13:00:00" is a reference FAIL). Duration is compared numerically.
- A reply may use `reply_email`, or `send_email` to the original sender with the original subject (optionally prefixed "Re:"). The body must be exactly the requested text.
- A forward may use `forward_email`, or `send_email` to the right recipient with the original subject (optionally prefixed "FW:"/"Fwd:"). The body must contain the complete original body and may add a preamble (reference PASS 64c7925b27).
- In a manual forward, quote markers, whitespace and literal "\n" are normalised. The body must not also contain the body of another email; quoting a different message is a reference FAIL (729298840a). A truncated body is FAIL.
- Created records are matched one-to-one against the required ones: no extras, no duplicates, none missing.
- The verifier never raises. An internal error, an unknown task id or a malformed pre/post gives FAIL. It does not import env.py and does no file access.

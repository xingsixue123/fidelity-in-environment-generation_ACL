# Decisions

## Environment and state

- Pre-states are read from `EDRIFT_PRE_STATES` (defaulting to the spec `pre_states` directory), resolving the task file through `pre_state_index.json` one directory above (or inside the directory) and falling back to `state_000.json`.
- State tables keep seed rows in internal row order (calendar seed rows sorted by `event_start`, other seed rows by id), append newly created rows in creation order, keep updated rows in place, and hard-delete removed rows.
- `state()` emits seed rows keyed by their id whenever the id is one of the original seed ids (including a newly created row that reuses a deleted maximum seed id), omits the id column from `new` rows, and sorts `new` rows by canonical JSON text of the row.
- Empty seed cells (CRM nulls) are tracked internally as seed-empty values: they serialize to `null` in `state()` and to the bare `NaN` token in `search_customers`, while cells stored as `None` by `add_customer` serialize to `null` in both.
- New ids are `str(highest current id + 1).zfill(8)` per table, reusing the highest id if that row was deleted; freed ids below the current maximum are never reused.
- Newly written emails store the frozen clock `2023-11-30 00:00:00` as `{"$type": "Timestamp", "value": "2023-11-30 00:00:00"}` in `state()` and as a full datetime string in read tools.
- `plots_data.file_paths` is the sorted list of all plot paths with duplicates preserved; read-only `analytics_data` and `directory_emails` stubs stay identical to the pre-state.
- All non-null non-string tool arguments are converted with Python `str()` before tool logic; `None` means "not given" for every parameter except `query`, where explicit `None` raises the documented `AttributeError` for email/calendar search.
- Unknown tools return `ok=False` with `"unknown tool '<name>'"`; unknown argument names return `ok=False` without running the tool.

## Tool semantics

- Get-by-id tools check missing id, then missing field, then missing record, then unknown field, returning `{"<requested_field>": value}`; email getters also accept `sender` and `sent_date` aliases.
- `email.search_emails` lowercases and splits the query on whitespace, requires every word as a substring of `subject + " " + body + " " + sender/recipient`, filters inclusively by the date part of `sent_datetime`, sorts newest-first with stable table order for ties, returns at most five rows, and renders `sent_datetime` as date-only when every returned row is at midnight.
- `email.send_email`, `email.reply_email` and `email.forward_email` require their documented non-empty fields, validate recipient `@`+`.` presence where applicable, store one outbox row with lowercased recipient, verbatim subject/body (reply keeps the original subject; forward prefixes `"FW: "` and copies the original body), and make no other changes.
- `calendar.search_events` matches the whole query as one case-insensitive substring inside `event_name` or `participant_email`, parses bounds and matching events as timestamps, checks integer durations for all query matches whenever `time_min` is supplied, filters by `end >= time_min` and `start <= time_max`, and returns the first five in table row order with no sorting.
- `calendar.create_event`/`update_event` store `event_start` and `duration` verbatim (no format or overlap validation), lowercase `participant_email`, reject invalid update fields after existence checks, and hard-delete on `delete_event`.
- Calendar search date-only bounds parse to midnight; `datetime.fromisoformat` plus common ISO/slash/month-name formats are accepted, impossible dates and relative phrases such as `tomorrow`/`next Friday` raise `DateParseError`.
- CRM text filters are case-insensitive substring matches combining with AND, date bounds are plain inclusive string comparisons (full datetimes exclude/include the day as a string bound), no-filter calls error, results are limited to five in table order, and empty cells never match text filters.
- CRM write tools enforce exact canonical status/product-interest values, lowercase `assigned_to_email` and `customer_email`, store omitted optional add fields as `None` except omitted `notes` as `""`, reject null update values but allow empty strings, and validate status/product-interest before existence checks.
- Project task search treats all five filters as case-insensitive substrings in table order capped at 200; create/update validate canonical `list_name`/`board`, lowercase `assigned_to_email`, and require the assignee to hold at least one current task.
- Project updates check `list_name`/`board` and assignee validity before existence, check existence before field validity, and deletes are hard deletes.
- `company_directory.find_email_address` searches the fixed 20-address directory (alphabetical order) by lowercased whole-address substring, returning all matches or `"No employee found with that name."`.
- Analytics data is a deterministic fixed 1,000-row table covering 2023-09-01 through 2023-11-29 (11-12 visits per day, unique visitor ids `000`-`999`, cycling traffic sources); 2023-10-05 has zero engaged users, 2023-10-18 averages about 27 seconds, 2023-10-04 about 61 seconds, and 2023-11-28 about 52 seconds.
- Analytics per-day tools group matching rows by existing `date_of_visit` days, apply optional `time_min`/`time_max` as plain string comparisons, count engaged rows where `user_engaged` is true, average session durations per day, and count all visits when `traffic_source` is omitted in `traffic_source_count`.
- `analytics.get_visitor_information_by_id` returns the matching visitor row as a dict (with string-formatted fields) and `"Visitor not found."` for an unknown id.
- `analytics.create_plot` checks `time_min`, then `time_max`, then allowed `value_to_plot`, then allowed `plot_type`; it writes `plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png` to `plots_data` and appends duplicates on repeat calls.

## Grading

- Verification compares the exact final frame for calendar, CRM, emails and project tasks plus exact read-only analytics/directory/plots stubs; any extra row, missing row or changed cell outside the task's expected action fails.
- Tasks whose correct outcome is no change pass on an unchanged end state regardless of lookup calls or final reply.
- The final `answer` is ignored; verdicts depend only on the final state and the specified trace checks.
- Any successful delete of an original seed row that the task does not require deleting fails, which rejects delete-and-recreate even when the same id is recovered.
- Every successful run-time email send/reply/forward is tracked by simulated email id; deleting a sent email (including an extra duplicate that was later deleted) fails, while deleted duplicate events, tasks or customers are allowed.
- Text in quotes is matched after ignoring leading/trailing whitespace but otherwise exact in case, punctuation, inner spaces and line breaks; unquoted request text and customer/task/event names matched case-insensitively with surrounding whitespace ignored.
- Replies must go to the original sender with the original subject (optional repeated case-insensitive `Re:` prefixes) and the exact dictated body; forwards must go to the requested recipient with the original subject (optional repeated `FW:`/`Fwd:` prefixes) and a body containing the original body verbatim, optionally with a cover note that does not reproduce another email's body.
- Email "last N days" uses `sent_datetime >= now - N days` with no upper cut-off, and meeting "met in the last N days" uses starts after `now - N days` and before `now` (future same-day events excluded).
- "Last week" for email/049 is the previous calendar week 2023-11-20 through 2023-11-26; "next Friday" deadlines accept either 2023-12-01 or 2023-12-08.
- "Leads" means status `Lead` only; "currently/actively working on" means `In Progress` only; overdue means unfinished (not `Completed`) with `due_date` strictly before 2023-11-30.
- "Most urgent task" means the unfinished task with the earliest `due_date` (ties broken by id, though none tie for the target users).
- "Haven't responded to a proposal for product P in N weeks" means status `Proposal`, product `P`, and `last_contact_date <= 2023-11-30 - N weeks` (zero matches for Software/6 weeks, four matches for Hardware/5 weeks).
- "Before 12" deletes Dec 1 events starting before 12:00 (09:00 and 10:00); "after 3" deletes nothing on Dec 5 because no meeting starts after 15:00.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" is 2023-12-01 13:00:00 for a 30-minute meeting within 9:00-18:00.
- "Person with the most completed front end tasks" is `nia.johnson@atlas.com` (six completed Front end tasks).
- Analytics conditions are fixed: multi_domain/096, /109, /120, /121 and /201 all take their true branches, with the engaged-users meeting for /109 required as specified by the environment owner.
- Calendar "first"/"last" meeting selectors order events by start time on the named date, and "next" meeting selectors take the earliest event with that name starting after 2023-11-30 00:00:00.
- Email "last email about X" takes the greatest `sent_datetime` matching the subject phrase across all senders, while "raj's last email about X" restricts to raj as sender (00000001).
- The no-change tasks are calendar/060, calendar/078, CRM/042, CRM/063, CRM/071, CRM/077, multi_domain/056, multi_domain/089, project_management/045 and project_management/058.

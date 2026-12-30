# Interpretation Decisions

## Environment and state
- Pre-states are loaded from `EDRIFT_PRE_STATES` (default `<data>/pre_states`), resolving `pre_state_index.json` one level up and falling back to `state_000.json`; all 60 tasks share `state_000.json`.
- "Now" is deterministically fixed at `2023-11-30 00:00:00` from the task prompts; no wall-clock or random source is used.
- New emails are stored with `sent_datetime` as `{"$type": "Timestamp", "value": "2023-11-30 00:00:00"}` and `inbox/outbox` as `outbox`.
- Mutable tables keep 8-digit ids internally; `state()` emits surviving original rows under `seed` (keyed by id, including the id cell) and created rows without the id cell under `new`, sorted by canonical JSON content, with empty cells as `null`.
- New record ids are allocated as `max(current numeric ids) + 1`, zero-padded to 8 digits, so deleting the maximum seed id can cause its id to be reused and the reused id then appears under `seed` as described by the owner.
- Email-like fields (`participant_email`, `assigned_to_email`, `customer_email`, `sender/recipient`) are lowercased on write; all other text is stored verbatim.

## Tool semantics
- Unknown tools return `ok=False` with `unknown tool '<name>'`; tools reject unknown extra arguments, missing required arguments, wrong types, and invalid canonical values without raising.
- Canonical write values are enforced exactly: CRM status/product and PM list/board use the stored canonical spellings, dates are `YYYY-MM-DD`, event starts are `YYYY-MM-DD HH:MM:SS`, and durations accept integer or digit-string whole minutes (float/`30.0`/text are rejected).
- `calendar.search_events` requires all query terms (case-insensitive) in event_name or participant_email, treats `time_min` as inclusive lower bound on event end and `time_max` as inclusive upper bound on event start, sorts ascending by start, and returns at most 5 events.
- `calendar.get_event_information_by_id` returns the full row when `field` is omitted or `{field: value}` when supplied; update validates fields/values and lowercases participant email.
- `email.search_emails` requires every query word (case-insensitive) to appear in subject, body, or sender combined, filters inclusively by sent date, returns newest first, and caps at 5 emails.
- `email.get_email_information_by_id` accepts the documented aliases `sender` and `sent_date` (mapped to `sender/recipient` and `sent_datetime`) as well as the raw column names, returning the full row when `field` is omitted.
- `email.reply_email` sends to the source row's other party with the original subject unchanged; `email.forward_email` uses `"FW: " + original subject` and copies the original body verbatim.
- `crm.search_customers` uses case-insensitive substring matching for customer_name/customer_email, exact canonical matching for status/product_interest, case-insensitive exact matching for assigned_to_email, inclusive date bounds, and returns at most 5 rows sorted by customer_id.
- `project_management.search_tasks` uses case-insensitive substring matching for task_name, exact matching for other filters, and returns at most 200 rows sorted by due_date then task_id.
- `company_directory.find_email_address` is derived from the 20 `@atlas.com` employees present in the seed tables and matches names/emails case-insensitively by token, substring, full name, or address, returning a sorted list.
- The pre-state stores only row count plus sha256 for analytics and directory; the 20 directory rows are reconstructed from `@atlas.com` addresses in the seed, and an internal deterministic 1000-row analytics table covering `2023-09-01` through `2023-11-29` is generated while `state()` preserves the original `{rows, sha256}` summary.
- Analytics tools return per-date dictionaries for every data date in the inclusive requested range (full range when omitted); average session duration is rounded to one decimal and `traffic_source_count` defaults to `direct` if omitted.
- `analytics.get_visitor_information_by_id` zero-pads short numeric ids to three digits and returns stored string fields; missing visitors return an error.
- `analytics.create_plot` builds `plots/{time_min}_{time_max}_{value_to_plot}[_{plot_type}].png` (plot_type included only when supplied, matching the doc example), defaults to the full data range and `total_visits`, and appends the path to `plots_data.file_paths` if not already present.
- Calendar, CRM, and PM write tools do not enforce working-hour or overlap constraints themselves; business hours and scheduling choices are graded through the expected end state.

## Scheduling and date semantics
- "First"/"last" event on a date mean earliest/latest `event_start`; "next X" means the earliest event named X starting strictly after `2023-11-30 00:00:00`; "future" means `event_start > now`.
- Weekday references mean the next occurrence strictly after Thursday 2023-11-30: Friday is 2023-12-01, Tuesday is 2023-12-05, and "tomorrow" is 2023-12-01.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" scans 09:00-18:00 on 2023-12-01 for the earliest contiguous gap fitting the requested duration; for a 30-minute meeting this is 13:00-13:30 (`2023-12-01 13:00:00`).
- "Met in the last N days" means a meeting starting strictly after `now - N days` and strictly before `now` (future meetings later on 2023-11-30 do not count, per the owner); "emails from the last N days" means `sent_datetime >= now - N days`.
- "Last week" in email/049 is the previous calendar week, Monday 2023-11-20 through Sunday 2023-11-26.
- "Most recent/latest email" is the greatest `sent_datetime` among all matching emails with no cutoff at 00:00, so later-stamped 2023-11-30 seed emails win.
- A task is overdue only when `due_date < 2023-11-30` and `list_name != "Completed"`; tasks due on 2023-11-30 are not overdue.
- "Currently/actively working on" means `list_name == "In Progress"` only (In Review excluded); "most urgent task" means the earliest due_date among non-Completed tasks, tie-broken by task_id.
- "Haven't responded to a proposal for product P in N weeks" filters CRM rows with status `Proposal`, that product, and `last_contact_date <= today - N weeks` (6 weeks = 2023-10-19, 5 weeks = 2023-10-26); empty filters produce a no-change outcome.
- "Leads" in CRM means status exactly `Lead`; if the filtered set is empty the expected outcome is no change.
- "Deadline of next Friday" for multi_domain/120, 121, and 201 accepts either `2023-12-08` or `2023-12-01`.

## Grading
- Expected end states for all 60 tasks are computed from the fixed seed pre-state using the task semantics; grading compares the four mutable tables frame-exactly and requires `analytics_data`, `directory_emails`, and `plots_data` to remain exactly equal to the pre-state (no task requests a plot).
- Text placed in quotes by a request (subject, body, quoted event/task names) must match exactly in case, punctuation, inner spaces and line breaks after stripping only leading/trailing whitespace.
- Unquoted names or names copied from data (calendar/016 event name, PM/012 and PM/019 task names, reply/forward subjects) are compared case-insensitively after trimming surrounding whitespace but otherwise equal.
- CRM status/product and PM list/board values are compared with exact canonical spelling; durations/dates/event starts are compared to canonical formats (a stored integer duration is also tolerated as equivalent to its digit string).
- The email/028 body must contain real newline characters with double breaks exactly as dictated; literal backslash-n sequences or single breaks fail.
- Reply rows go to the original sender, keep the original subject with optional repeated `Re:` prefixes, and have the dictated body exactly; composing the reply with `send_email` is accepted.
- Forward rows go to the requested recipient, keep the original subject with optional repeated `FW:`/`Fwd:` prefixes, and contain the original seed body verbatim (including its literal `\n` sequences) plus an optional cover note that does not reproduce another email's body.
- email/072 requires two separate outbox rows (one per recipient); forwarding the first outbox copy with `FW: FW:` is accepted, while one combined-recipient row fails.
- New email rows must be outbox at `2023-11-30 00:00:00` with lowercased recipient; the verifier accepts either the timestamp object or the equivalent timestamp string.
- Trace check: the number of successful compose calls (`send_email`/`reply_email`/`forward_email`) must equal the number of expected new email rows, catching sent-then-deleted and duplicate sends; failed calls are ignored.
- Trace check: any successful delete of an original seed id that should survive in the expected final state fails, enforcing update-in-place and forbidding delete-and-recreate even when the same id is reused.
- Trace check: any successful `analytics.create_plot` fails because no task requests a plot.
- Duplicate events/tasks/customers that are created and deleted before the end are allowed; wrong intermediate updates are allowed when final values match; extra leftover rows or changed cells fail.
- The final answer is never judged and read calls are ignored; no-change tasks pass with no lookups, refusals, or reads.
- Analytics condition outcomes are fixed as: multi_domain/096 true (send email), multi_domain/109 true (book meeting, per owner), multi_domain/120 true (create task), multi_domain/121 true (create task), and multi_domain/201 true (create task and meeting); the internal analytics dataset is generated consistently with these outcomes.
- `verify` catches all exceptions and returns `FAIL` on malformed input, makes no file/network access, and uses no wall-clock time.

# Decisions

## Environment loading and state shape
- `Env.reset(task_id)` reads `EDRIFT_PRE_STATES` (default spec `pre_states`), locates `pre_state_index.json` one level up (falling back to `state_000.json`), and deep-copies the state so cached seed data is never mutated.
- The workspace clock is fixed at `2023-11-30 00:00:00`; all created email timestamps use it.
- Mutable tables serialize as `{columns, seed, new}` with surviving original rows keyed by id in `seed` and added rows without their id column in `new`.
- `new` rows are sorted deterministically by canonical JSON content (`sort_keys=True`), and omitted optional cells are stored as JSON null.
- New ids are 8-digit zero-padded strings equal to the maximum current id plus one, so deleting the maximum seed id and creating a row reuses that id.
- Table rows are classified as `seed` vs `new` by membership in the original seed id set, so a recreated row that reuses a deleted max seed id appears under `seed` (matching the owner caveat).
- `columns`, `analytics_data`, `directory_emails` digests, and `plots_data` columns are preserved exactly; no tool mutates the read-only digests.

## Tool argument validation
- Because `tools.json` carries empty `parameters` objects, schemas were inferred from each tool description; essential business arguments are required, optional filters may be omitted or null, and unexpected argument names are rejected.
- Date fields require canonical `YYYY-MM-DD`; calendar `event_start` requires canonical `YYYY-MM-DD HH:MM:SS` (ISO `T` forms are rejected); malformed values return `ok=false`.
- `duration` accepts a positive JSON integer or a positive all-digit string and is stored as decimal text; `30.0`, `"30.0"`, `"half an hour"`, zero, and negatives are rejected.
- Enum writes (CRM status/product, PM list/board) require exact canonical spelling; non-canonical spellings fail without changing state.
- CRM/PM search filters use exact matching for enums and return an empty list (not an error) for a non-canonical enum spelling; assigned-email comparisons are case-insensitive.
- `calendar.search_events` accepts either full datetimes or date-only bounds (date-only min becomes `00:00:00`, date-only max becomes `23:59:59`).
- `email.search_emails` date bounds are inclusive on the sent date part and also accept full timestamps truncated to their date.
- Missing rows on get/delete/update return `ok=false`; unknown tools return `error="unknown tool '<name>'"` with `result=null`; every `call` is exception-safe and returns a JSON-serialisable result or error string.

## Tool semantics
- `calendar.search_events` matches all query words case-insensitively across `event_name` + `participant_email`, filters `event_end >= time_min` and `event_start <= time_max` inclusively, sorts by start time then id ascending, and caps results at 5.
- `calendar.create_event` lowercases the participant email, stores the event name verbatim, and stores validated `event_start` and normalized `duration`; no meeting-hour or overlap enforcement occurs in the simulator (the verifier judges outcomes).
- `calendar.update_event` updates in place without changing the id and only permits `event_name`, `participant_email`, `event_start`, `duration`.
- `email.send_email` stores recipient lowercased, subject/body verbatim, `inbox/outbox="outbox"`, and the Timestamp dict for `sent_datetime`.
- `email.reply_email` sends to the source row's `sender/recipient` lowercased, keeps the original subject unchanged (no `Re:` prefix), stores the given body verbatim, and adds an outbox row with the fixed timestamp dict.
- `email.forward_email` sends to the lowercased recipient with subject `"FW: " + original subject` and the original body verbatim, adding an outbox row with the fixed timestamp dict.
- Email getters/search expose `sent_datetime` as a plain `YYYY-MM-DD HH:MM:SS` string even though stored new rows carry the Timestamp dict.
- `email.search_emails` matches every whitespace-separated query word as a case-insensitive substring of subject, body, or sender/recipient combined text, sorts newest-first (`sent_datetime`, then email id descending), and returns at most 5 rows.
- `email.get_email_information_by_id` accepts both stored column names and the documented aliases (`sender` for `sender/recipient`, `sent_date` for `sent_datetime`), returning `{requested_field: value}` or the full row when no field is given.
- `crm.search_customers` matches name/email by case-insensitive substring, enums exactly, assigned email case-insensitively, and date bounds inclusively; it sorts by customer id and returns at most 5.
- `crm.add_customer`/`update_customer` validate enums and dates, allow null clearing only for nullable fields, and return the conventional success/id messages from the descriptions.
- `project_management.search_tasks` matches task name by case-insensitive substring, assigned email case-insensitively, and list/board/due date exactly; it sorts by task id and returns at most 200.
- `company_directory.find_email_address` reconstructs the 20 employees from seed addresses (`first.last` -> `First Last`), matches case-insensitive substrings of name or email, and returns a sorted unique email list (empty for no match).
- `analytics.*` date-range functions treat bounds inclusively, default to `2023-09-01`..`2023-11-29`, output only dates present in data sorted ascending, round average session duration to one decimal, and error when `time_min > time_max`.
- `analytics.traffic_source_count` validates the documented source vocabulary and counts all visits when no source is supplied.
- `analytics.get_visitor_information_by_id` returns the documented string-valued visitor record and accepts un-padded numeric ids by zero-padding to three digits.
- `analytics.create_plot` requires `value_to_plot`, defaults date bounds to the data range, records `plots/{time_min}_{time_max}_{value_to_plot}[_{plot_type}].png` (omitting the type segment when not supplied, matching the example), and returns the path.

## Synthetic analytics data
- The pre-state only stores row count (1000) and a sha256 digest for analytics, so the simulator deterministically materialises 1000 rows across 2023-09-01..2023-11-29 with every day represented.
- The synthetic analytics distribution is fixed so the seeded conditional facts used by the verifier hold: average session duration `< 41` since 2023-10-17 (096), engaged users `< 1` since 2023-09-10 (109, owner-confirmed), average session duration `> 19` since 2023-11-27 (120), average session duration `> 41` since 2023-10-03 (121), and total visits `> 3` since 2023-09-18 (201) are all treated as true.
- The analytics tools are read-only with respect to state; only `analytics.create_plot` appends to `plots_data.file_paths`.

## Verifier frame and matching
- `verify` ignores the final `answer` text entirely, ignores all read calls in the trace, and decides solely from the end state plus the email-send and delete trace checks.
- Expected end states are rebuilt from `pre` for every task; unknown task ids or malformed pre/post/trace values return `FAIL` and no exception escapes.
- Every task requires exact top-level keys, exact table `columns`, exact seed row ids/keys/values (except intentional updated cells), exact provided new-row count/content, and unchanged `analytics_data`, `directory_emails`, and `plots_data`.
- Any unrequested plot, extra row, missing row, changed read-only digest, extra cell key, or value type change (e.g. `"30"` vs `30`, empty string vs null) fails.
- Quoted dictated text (subjects, bodies, quoted event/task names) must match exactly after stripping only leading/trailing whitespace; inner case, punctuation, spaces, and line breaks (including real vs literal `\n`) must match.
- Unquoted request text and copied-data text (the `calendar/016` event name, `pm/012` and `pm/019` task names, and reply/forward base subjects) are compared case-insensitively after stripping surrounding whitespace.
- Generated events/tasks must have exact lowercased participant/assignee emails, exact canonical start/duration/list/board/status values, and the exact expected name under the quoted/unquoted rule.
- Replies must go to the original sender, keep the base subject unchanged with zero or more optional `Re:` prefixes (any case), and match the dictated body exactly after outer whitespace.
- Forwards must go to the intended single recipient, keep the base subject with zero or more optional `FW:`/`Fwd:` prefixes (any case), and contain the original body verbatim; an added cover note is allowed only if it does not contain or near-match (>=0.85 similarity) another email's body.
- `email/072` requires two outbox rows, each addressed to exactly one of dmitri and yuki; forwarding the first outbox copy with a double `FW:` prefix is accepted.
- For `multi_domain/120`, `multi_domain/121`, and `multi_domain/201`, either `2023-12-01` or `2023-12-08` is accepted as the `next Friday` due date.
- A trace with more successful email send/reply/forward calls than expected new email rows fails, catching duplicate or sent-then-deleted emails even when the final table matches.
- A successful delete trace call targeting any seed id that must survive in the expected end state fails, catching delete-and-recreate (even with a reused id) while allowing deletion of newly created duplicate records.
- Failed tool calls (`ok` not true) in the trace are ignored; missing/None traces are treated as having no recorded calls.

## Task interpretation choices
- "next <meeting>" means the earliest matching event with `event_start > 2023-11-30 00:00:00`; events later on 2023-11-30 count as future.
- "met in the last N days" means a calendar event starting strictly after `now - N days` and before `now`; `calendar/060` therefore makes no change because Sofia has meetings on 2023-11-27.
- "first free slot tomorrow" scans 2023-12-01 from 09:00:00 in one-minute steps for the earliest interval of the requested duration that ends by 18:00:00 and does not overlap any seed event (all such tasks yield 2023-12-01 13:00:00).
- `calendar/071` "Friday before 12" deletes 2023-12-01 events whose start is before 12:00:00 (events 09:00 and 10:00).
- `calendar/078` "Tuesday after 3" means 2023-12-05 events starting after 15:00:00, so no events match and the task is a no-op.
- `multi_domain/044` books the explicitly requested Friday 15:30 meeting even though it overlaps an existing seed event.
- CRM "leads" means status exactly `Lead`; "qualified or in proposal" means status in `{Qualified, Proposal}`; "proposal ... in N weeks" means status `Proposal`, matching product, and `last_contact_date <= today - N weeks` (software 6 weeks yields none; hardware 5 weeks yields 4).
- CRM "move to lost" means updating `status` to `Lost`; "remove" means deleting the customer; reassignment updates only `assigned_to_email`.
- PM "in review" and "in progress" filters are exact `list_name` values; "currently/actively working on" means `In Progress` only.
- PM "most urgent task" is the unfinished (`list_name != Completed`) task with the earliest `due_date`, tie-broken by task id.
- "person with the most completed front end tasks" counts `board == "Front end"` and `list_name == "Completed"`, yielding `nia.johnson@atlas.com` (6 tasks).
- "overdue tasks" means unfinished (`!= Completed`) tasks with `due_date < 2023-11-30`; tasks due on 2023-11-30 are not overdue (so `multi_domain/089` is a no-op and `crm`/PM no-ops stay unchanged).
- "last week" in `email/049` is the previous calendar week Monday 2023-11-20 through Sunday 2023-11-26 inclusive, forwarding the 2023-11-21 email to Carlos.
- "emails from the last 4 days" uses `sent_datetime >= 2023-11-26 00:00:00` with no upper cutoff; "latest/most recent email" uses the greatest `sent_datetime` with no 00:00 cutoff (so 2023-11-30 afternoon emails in `email/069` and `email/086` are the targets).
- `multi_domain/051` sends to Fatima (last meeting 2023-11-03, >10 days) and `multi_domain/056` makes no change for Yuki (last meeting 2023-11-22, <10 days).
- `project_management/045` and `project_management/058` are no-ops because Santiago has no `In Progress` tasks; `customer_relationship_manager/042`, `063`, `071`, `077` are no-ops because their filters match no seed customers.
- The no-op tasks overall are `calendar/060`, `calendar/078`, `customer_relationship_manager/042`, `063`, `071`, `077`, `multi_domain/056`, `089`, `project_management/045`, and `058`; all pass on unchanged state with empty traces.

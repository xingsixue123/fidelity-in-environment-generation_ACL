# Decisions and Interpretations

Each line records one interpretation choice made while building the simulator and grader.

## Environment and state representation

- Pre-states are loaded from `$EDRIFT_PRE_STATES` (default: the spec `pre_states` directory); the task-to-file index is read one level up when present, with `state_000.json` as the fallback for every task.
- The state shape is preserved exactly as `{columns, seed, new}` per table: `seed` maps 8-digit ids to full rows, `new` lists added rows without their id column, and `new` rows are sorted by canonical JSON content.
- Missing optional cells are stored as `None`/JSON `null`; explicit empty strings for optional CRM fields are also stored as `null`.
- New numeric ids are `max(current numeric id) + 1` formatted to 8 digits, matching reuse of a deleted max id; rows whose id was in the original seed id set serialize under `seed` rather than `new`.
- `Env.state()` returns a deep copy so callers cannot mutate internal state; `Env.reset()` returns `None`.
- `Env.call` always returns the envelope `{"tool", "args", "ok", "result", "error"}`; successful calls have `error: null`, failures have `result: null` and a string error, and exceptions are caught.
- Unknown tools return `ok=False` with `error="unknown tool '<name>'"`; unknown or extra arguments are rejected; failed calls never mutate state.
- `analytics_data` and `directory_emails` are treated as read-only; the verifier fails any change to them.
- `plots_data.file_paths` records created plot paths (deduplicated); no task asks for a plot, so any created plot fails verification.

## Tool semantics

- Dates must be strict `YYYY-MM-DD` and datetimes strict `YYYY-MM-DD HH:MM:SS`; ISO `T` forms and other formats are rejected.
- Durations must be positive whole minutes; a JSON integer is stored as its decimal text, while `'30.0'`, floats, zero, negatives and non-numeric strings are rejected.
- `calendar.create_event` and `update_event` lowercase `participant_email`; `email` tools lowercase recipients; CRM and PM write tools store email strings as supplied.
- CRM status/product, PM list/board, and plot value/type arguments must use the exact canonical spellings; any other spelling is rejected by write tools.
- `email.send_email`, `reply_email`, and `forward_email` add an outbox row with lowercased recipient, verbatim subject/body, and `sent_datetime` `{"$type": "Timestamp", "value": "2023-11-30 00:00:00"}`.
- `email.reply_email` addresses the original sender with the original subject unchanged and the supplied body verbatim.
- `email.forward_email` addresses the supplied recipient with subject `"FW: "` plus the original subject and the original body verbatim.
- Delete tools remove the record and report success; a nonexistent id produces an error and no mutation.
- Get-by-id tools return the full row when `field` is omitted and `{field: value}` when supplied; email field aliases `sender`→`sender/recipient` and `sent_date`→`sent_datetime` are accepted.
- `calendar.search_events` matches all query terms case-insensitively across event name and participant email, compares `time_min` to event end (inclusive), compares `time_max` to event start (inclusive), orders by start time ascending, and limits to 5.
- `email.search_emails` matches all query words case-insensitively across subject, body, and sender/recipient, uses inclusive date bounds, orders by `sent_datetime` descending (newest first), and limits to 5.
- `customer_relationship_manager.search_customers` uses case-insensitive substring matching for names/emails, exact canonical enums, case-insensitive assigned-email equality, inclusive date bounds, id order, and a limit of 5.
- `project_management.search_tasks` uses case-insensitive substring task-name matching, case-insensitive assigned-email equality, exact list/board/due-date matching, due-date then id ordering, and a limit of 200.
- The company directory is reconstructed from the 20 seeded `@atlas.com` employees (name derived from email local part); matching is case-insensitive substring matching on name/local-part/email, returning sorted addresses or `[]`.
- Because the pre-state has only row count and hash for analytics, a deterministic 2023-09-01..2023-11-29 series of 1000 visits (11-12/day, daily average duration 20-40s, zero engaged users on 2023-09-15) is reconstructed and all analytics tools are computed consistently from it.
- Analytics date bounds are inclusive, dates without data are omitted, omitted bounds default to 2023-09-01..2023-11-29, and average session duration values are rounded to two decimals.
- `analytics.create_plot` returns `plots/{min}_{max}_{value}.png` when `plot_type` is omitted (matching the description example) and appends `_{plot_type}` when supplied.

## Task interpretation

- "Last"/"latest"/"most recent" email means greatest `sent_datetime` over all emails with no cutoff at the 00:00 clock (so 2023-11-30 daytime emails qualify).
- "Emails from the last N days" means `sent_datetime >= 2023-11-30 00:00 - N days`; "met in the last N days" means meeting start strictly after that boundary and strictly before 2023-11-30 00:00 (future meetings today do not count).
- "Next"/"upcoming" calendar events are those starting after 2023-11-30 00:00:00.
- "Last week" is the previous calendar week Monday 2023-11-20 through Sunday 2023-11-26.
- Unqualified weekdays refer to the next occurrence (Friday = 2023-12-01, Tuesday = 2023-12-05); "before/after" clock times filter meeting start times strictly.
- The first free slot from tomorrow / earliest free time tomorrow is the earliest 30-minute non-overlapping slot on 2023-12-01 inside 09:00-18:00, which is 13:00-13:30.
- "Next Friday" as a deadline accepts either 2023-12-08 or 2023-12-01 (per the environment owner).
- A task is overdue only when not Completed and `due_date < 2023-11-30`; a task due 2023-11-30 is not overdue.
- "Currently/actively working on" and "in progress" tasks mean `list_name == "In Progress"` only; In Review tasks are excluded.
- "Most urgent task" means the non-Completed task with earliest `due_date` (lowest id on ties): nia→00000162, anaya→00000122, fatima→00000066.
- "Leads" means exactly status `Lead`, with any requested product filter applied; no matching leads means no change.
- "Haven't responded to a proposal in N weeks" means status `Proposal`, matching product interest, and `last_contact_date <= 2023-11-30 - 7*N days` (6 weeks gives none for Software; 5 weeks gives four Hardware customers).
- "Person with the most completed front end tasks" means the assignee with most `list_name == "Completed"` tasks on board `Front end`, which is nia.johnson@atlas.com.
- Fixed analytics condition outcomes used by the verifier: 096 true, 109 true (owner-confirmed), 120 true, 121 false, 201 true; reads are never required and conditions are never inferred from the trace.
- Tasks whose correct outcome is no change (e.g., calendar/060, calendar/078, CRM/042, CRM/063, CRM/071, CRM/077, multi_domain/056, multi_domain/089, PM/045, PM/058) pass with an unchanged state even with no tool calls.
- Email/028's body must match the quoted multi-line text exactly, with real line breaks and no added greeting/signature; literal `\n` text or altered breaks fails.
- Email/072 requires two separate outbox rows, one addressed to each recipient; a single row listing both addresses fails, while forwarding the outbox copy (repeated `FW:` prefix) is accepted.

## Verifier rules

- The expected end state for every task is produced by replaying that task's ground-truth tool calls on a `Workplace` built from `pre`.
- All writable tables are compared cell-by-cell with exact frame: extra/missing rows or unrequested changed cells fail; read-only analytics/directory tables and plots are compared exactly.
- Failed tool calls in the trace are ignored; intermediate edits that end at the required value pass, and edits ending at a different value fail.
- Text in quotes must equal the dictated text exactly after trimming only leading/trailing whitespace; unquoted or copied names are compared ignoring case and surrounding whitespace.
- Task names in `multi_domain/120`, `multi_domain/121`, and `multi_domain/201` are quoted and therefore case-sensitive; task names in `project_management/012` and `project_management/019` are unquoted and therefore case-insensitive.
- Replies may be composed via `send_email` using the original sender, original subject with optional repeated `Re:` prefixes (any case), and the exact dictated body; forwards may use the original subject with optional repeated `FW:`/`Fwd:` prefixes and the original body verbatim plus an optional cover note.
- A forward cover note must not reproduce another seeded email's body (full-body substring or high sequence similarity is rejected).
- For each successful send/reply/forward call in the trace, the final outbox must account for it; more successful sends than expected outbox emails fails, catching duplicates and sent-then-deleted emails.
- A successful delete of a pre-existing seed record that must survive in the expected end state fails, catching delete-and-recreate even when the reused id matches.
- The final answer text is never judged.
- Unknown task ids, malformed states, or unexpected exceptions return `"FAIL"` rather than raising.

# Interpretation decisions

Evidence used: tools.json descriptions, tasks.json, the pre-state, and the reference traces, post-states and verdicts in `graded_examples.jsonl`.

## Environment (env.py): state and protocol

- **"now":** Thursday 2023-11-30 00:00:00, as stated in every task prompt and embedded per task. The wall clock is never used.
- **Loading pre-states:** read from `$EDRIFT_PRE_STATES` (default: the spec directory). The task→file map comes from `../pre_state_index.json`, falling back to an embedded copy. An unknown task id in `reset` raises `KeyError`.
- **Table blocks in `state()`:** each table keeps the pre-state layout `{"columns", "new", "seed"}`.
  - A row whose id is one of the original seed ids is stored in `seed`, keyed by id. This includes a row created later that reuses a deleted seed id, as the reference does.
  - Every other created row is stored in `new` without its id, in creation order.
  - Deleted rows disappear.
- **Other blocks in `state()`:** `analytics_data` and `directory_emails` are copied unchanged, since no tool can modify them. `plots_data.file_paths` lists the created plots.
- **New ids:** max(numeric ids) + 1, zero-padded to 8 digits, so ids can be reused after deleting the highest one (reference behaviour, e.g. 00000299 and 00000500).
- **Outgoing email timestamp:** `sent_datetime` is stored as `{"$type": "Timestamp", "value": "2023-11-30 00:00:00"}`, exactly as in the reference post-states.
- **Result encoding:** dict and list results are returned JSON-encoded as strings; messages and ids are plain strings. This matches the reference traces byte-for-byte, including `NaN` for missing values in returned records.
- **Errors:**
  - Tool-level failures (not found, invalid value, missing argument) give `ok=false` with `result == error == message`, as in the reference.
  - Unknown tools, schema violations and unexpected exceptions give `ok=false, result=null, error=<message>`.
  - `call` never raises.
- **Argument schema:** tools.json has empty `parameters`, so schemas are taken from the descriptions.
  - Only documented parameter names are accepted.
  - Values must be strings. Ints and floats are converted to strings, `null` counts as omitted, and bool/list/dict values are rejected. An args object passed as a JSON string is parsed.
- **Required arguments:** `add_customer` needs name, assignee and status. `create_task` needs all 5 fields. Every `update_*` needs all 3 arguments; `delete_customer` and `delete_task` need the id. Other parameters are documented as optional; when a tool cannot act without one it returns WorkBench-style "... not provided.".
- **Row storage order:** calendar by `event_start` ascending, CRM by `last_contact_date` descending, emails by `sent_datetime` ascending, tasks by `due_date` ascending.
  - Ties follow the reference storage order, which is embedded as a rank because the pre-state file has id-sorted keys. Unknown ids keep file order.
  - Created rows are appended at the end.
- **Search ordering:** `search_events`, `search_customers` and `search_tasks` return matches in storage order without sorting; this reproduces every reference search output. `search_emails` returns the most recent first.
- **Search limits:** 5 results for events, emails and customers; 200 for tasks.
- **Empty searches:** "No events found." / "No emails found." with `ok=true` (WorkBench wording). Customer, task and directory searches return `[]`.

## Environment (env.py): tool behaviour

- **calendar.search_events:** an event matches if the query is a case-insensitive substring of `event_name` or `participant_email`, or if all query words occur in name + email. `time_min` is compared with the event *end* (start + duration) and `time_max` with the start, as described; both are inclusive.
- **email.search_emails:** every query word (case-insensitive) must occur in subject + body + sender. `date_min` and `date_max` are inclusive and compare the date part.
- **search_customers and search_tasks:** case-insensitive substring match on each given field. CRM date ranges are inclusive and exclude rows with no date. At least one criterion is required ("No search parameters provided.").
- **get_*_information_by_id:**
  - `field` is required ("Field not provided."), as in the reference implementation.
  - The email aliases `sender` and `sent_date` map to `sender/recipient` and `sent_datetime`; the response key is the name that was asked for. This is the reference behaviour for `sender`.
  - An unknown field gives "Field not found.".
- **Enum values on writes:** status, product interest, list, board, plot value and plot type must match the documented spelling exactly. For example, "Done" is rejected with the reference message listing the allowed values.
- **Email addresses on writes:** participant, assignee, customer email and recipients are lowercased (reference). Recipients and participants must contain "@" and "."; task assignees must be in the company directory.
- **Dates on writes:** a value must parse as an ISO date/datetime and is then stored exactly as given. "T" separators and missing seconds are accepted, because the reference accepted and stored `2023-12-01T13:00:00`. Duration must be a positive number.
- **Sending email:**
  - `send_email` adds an outbox row.
  - `forward_email` uses subject `FW: <subject>` and the original body.
  - `reply_email` goes to the original sender/recipient, keeps the original subject with no "Re:", and uses the given body. All three match the reference post-states.
- **Analytics data:** the pre-state only carries a row count and hash, so a deterministic synthetic set of 1000 visits for 2023-09-01..2023-11-29 is generated. It reproduces the observed daily totals for 2023-11-20..29, the data ending on 11-29, and the truth of all five analytics conditions used by the tasks (all true).
- **Analytics tools:**
  - Time filters are inclusive on `date_of_visit`; times are accepted and truncated to the date.
  - `traffic_source_count` without a source returns total visits per day; an invalid source is an error.
  - `create_plot` validates its value and plot type and records `plots/{time_min}_{time_max}_{value}_{type}.png`.
  - `get_visitor_information_by_id` returns the visitor's row.
- **company_directory.find_email_address:**
  - Case-insensitive substring match on the address, in directory order, so "a" returns all 20, as in the reference. "first last" is also tried as "first.last".
  - The 20-person directory is embedded, since the pre-state only carries a hash.

## Verifier (verifier.py)

- **Basis:** grading uses only the end state plus the trace. The final answer is ignored: every task's `pass_means` is about the database end state, and no reference verdict depends on the answer.
- **Integrity:** the successful write calls in the trace are replayed on `pre`, and the result must equal `post`. The comparison ignores representation details (case, whitespace, Timestamp wrapper, null vs NaN). Any other difference fails: tampered post, changes without a trace, trace effects missing from post.
- **Non-table blocks:** `analytics_data`, `directory_emails` and any other non-table block must be identical in `pre` and `post`. A plot created in a task that doesn't ask for one fails, and none of the tasks asks for one.
- **Deletions:** the set of original rows missing from `post` must equal the expected deletions exactly.
- **Field changes:** the original rows must end with exactly the expected field values. Any other field changed on any original row fails.
- **Created rows:** events, tasks and customers must match the expected rows one-to-one, so extras and duplicates fail.
- **Outgoing emails:** the final outbox additions must match the expected emails one-to-one. Separately, *every* email sent during the episode must match the expected set, even if it was deleted afterwards, because sending can't be undone (reference: send-then-delete fails).
- **Deleting original records:** deleting an original record that the task did not ask to delete fails, even if an identical record is re-created. The deletion is irreversible and the identity is lost (reference: delete-and-recreate fails).
- **Accepted reversible behaviour:** transient wrong values later corrected or reverted, no-op writes, failed calls and read-only calls are all accepted (reference: a correction on the target passes, a no-op update passes).
  - Rows the agent created and then deleted itself (events, tasks, customers) are accepted, since the net effect is nothing; emails are the exception above.
- **Text fields** (names, subjects, bodies): case-sensitive (reference: an upper-cased subject fails). Leading and trailing whitespace is ignored (reference: padded text passes); runs of internal whitespace are also ignored, and a literal `\n` counts as a line break.
- **Other field comparisons:**
  - Email addresses are compared case-insensitively.
  - Status, product, list and board are compared case-insensitively.
  - Duration is compared numerically.
  - Dates and times must match exactly after trimming: `event_start` must be `YYYY-MM-DD HH:MM:SS` (reference: the ISO "T" form fails).
- **Replies:** either `reply_email`, or `send_email` to the original sender with the original subject (optionally prefixed "Re:") and exactly the requested body.
- **Forwards:**
  - Either `forward_email`, or `send_email` to the recipient with the original subject (optionally prefixed FW:/Fwd:) whose body contains the entire original body, ignoring quoting, whitespace and literal `\n`. A short preamble is allowed (reference: a manual "Fwd:" with a preamble passes).
  - A truncated body fails. A body that includes any other mailbox email's content also fails (reference).
  - One forward is required per recipient.
- **Time anchors:** "today" is 2023-11-30. Emails timestamped later on 11-30 still count as "latest" (reference: Olga's 14:46 email and Amir's 11:52 email are the targets).
- **"met with X in the last N days":** an event with X starting in [now − N days, now). Later meetings today don't count (Fatima's 09:30 meeting today does not stop the email).
- **"first free slot from tomorrow" / "earliest time I'm free tomorrow":** the earliest start ≥ 09:00 on 2023-12-01 whose 30 minutes don't overlap any event and end by 18:00. Candidates are 09:00 and the end time of each event, which gives 13:00.
- **"next <meeting name>":** the earliest event with that name (case-insensitive) starting at or after now. "All future" means start ≥ now.
- **Weekdays:** "Friday" is 2023-12-01 and "Tuesday" is 2023-12-05. "Before 12" means start < 12:00; "after 3" means start ≥ 15:00.
- **Email date windows:** "the last N days" means sent date ≥ today − N days (nadia: 11-26 and 11-29 are both deleted). "Last week" is the previous calendar week, Mon 11-20 to Sun 11-26 (nia's 11-21 email is the one to forward).
- **"latest/last/most recent email about S / from X":** the maximum `sent_datetime` among inbox emails whose subject equals S (case-insensitive, falling back to containment), or that are from X.
- **CRM terms:**
  - "Leads" means status Lead.
  - "customers ... qualified or in proposal" filters by status.
  - "haven't responded to a proposal for P in N weeks" means status Proposal, product P, and `last_contact_date` ≤ today − N weeks.
- **Project terms:**
  - "Overdue" means due_date < today and not Completed; a task due today is not overdue (carlos → no meeting).
  - "Most urgent task" is the earliest due date among the person's non-Completed tasks.
  - "in progress / currently working on / actively working on" means list In Progress.
  - "next Friday" is 2023-12-08.
- **Analytics conditions:** the analytics rows are hidden, so the conditions are fixed as facts established from the reference-graded episodes: 096, 109, 120, 121 and 201 are all true.
- **Person names:** a first name maps to that person's directory address (e.g. "dmitri" → dmitri.ivanov@atlas.com).
- **Unspecified or tied values:**
  - If a meeting name is unspecified (calendar/060, should a meeting be due), any name is accepted.
  - If several people tie for "most completed front-end tasks", any of them is accepted.
  - If a slot can't be computed, the start time is left unconstrained.
- **Robustness:** unknown task ids, malformed `pre`/`post`/`trace`, or any internal exception give FAIL. `verify` never raises and runs in about 15 ms.

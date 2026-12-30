# DECISIONS

One line per interpretation choice. "Now" is 2023-11-30 00:00:00 (Thursday) for every task, as each task statement says.

## Data / state

- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states/`). The task -> file map comes from `../pre_state_index.json` if present, otherwise from the copy embedded in env.py. An unknown task, or a mapped file that is missing, falls back to the first `*.json` in the directory.
- `state()` returns the pre-state structure unchanged in shape: tables keep `columns`, `seed` (id -> record) and `new` (list).
- Updates change records in place (in `seed`, or in `new` for records created during the episode).
- Deletions remove the record from `seed`, or from `new`.
- Created records are appended to `new` as full dicts in column order.
- New IDs are 8-digit, zero-padded, one more than the highest ID ever seen in that table during the episode. IDs never repeat after a deletion.
- `analytics_data` and `directory_emails` are read-only. They are returned exactly as in the pre-state.
- `plots_data.file_paths` gains one entry per successful `create_plot` call.
- The pre-state has only a row count and sha256 for analytics, not the rows. The env therefore generates 1000 deterministic rows (sha256-seeded, so no RNG version drift).
  - Dates run 2023-08-01..2023-11-29, every day has data, and visitor IDs are "000".."999".
  - Page views are 1-10, session duration 1.0-60.0 s, the traffic source is one of 4, and about 40% of visitors are engaged.
  - If a pre-state ever contains real rows (a list), those are used instead.
- The pre-state also lacks directory rows. The directory is rebuilt as the 20 distinct addresses at the company domain found in emails, calendar, CRM owners and task assignees. If the pre-state ever has a list of rows, those are used.
- The sha256 values could not be reproduced from any reconstruction, so they are not checked.

## Tool semantics (env.py)

- Argument schemas in tools.json are empty, so the argument names and meanings come from the docstrings.
- An argument name the docstring doesn't list is an error that names the allowed arguments.
- Values must be strings. Ints and floats are converted to strings; bools, lists and dicts are rejected. `null` counts as "not provided".
- Parameters marked "optional" that are functionally required are errors when missing: the IDs, the fields of `update_*` calls, the send/forward/reply fields, every `create_event` field, the `create_task` fields, `find_email_address(name)`, and `traffic_source`. So are `time_min`, `time_max` and `value_to_plot` in `create_plot`.
- The `ok`/`error` split:
  - Unknown tool, bad argument, unknown ID or invalid value → `ok=false`, with a message.
  - A search with no hits → `ok=true` and `[]`.
  - An analytics range with no data → `ok=true` and `{}`.
- Every exception is caught, so `call()` never raises.
- Enumerated values (status, product_interest, list_name, board, traffic_source, plot_type, value_to_plot) are matched case-insensitively, and treating `-`/`_` like a space, then stored in their canonical spelling (e.g. "won" becomes "Won", "In progress" becomes "In Progress").
- Datetimes accept `YYYY-MM-DD HH:MM:SS`, `YYYY-MM-DDTHH:MM:SS` and the same without seconds, and are stored as `YYYY-MM-DD HH:MM:SS`. Dates must be `YYYY-MM-DD` (a datetime is truncated) and are stored in ISO form.
- `calendar.search_events`:
  - Matching: every whitespace-separated query word must appear, case-insensitively, in `event_name + participant_email`. An empty query matches everything.
  - Time bounds: `time_min` is compared with the event's END and `time_max` with its START, both inclusive, as documented. A date-only `time_min` means 00:00:00 and a date-only `time_max` means 23:59:59.
  - Results are sorted by start time (then ID), at most 5.
- `calendar.create_event` / `update_event`:
  - The duration must be a positive whole number of minutes and is stored as a string, e.g. "30".
  - The participant email must look like an address and is lower-cased. External addresses are allowed.
  - The 9am-6pm rule is the user's constraint, not the tool's, so the tool does not enforce it.
- `get_*_information_by_id` with no `field` returns the whole record. An unknown field is an error.
- `email.get_email_information_by_id` accepts the documented field names "sender" and "sent_date" as well as the column names. The key in the result is the field name that was asked for.
- `email.search_emails`:
  - Every query word must be a case-insensitive substring of subject + body + sender/recipient.
  - `date_min`/`date_max` are compared with the date part of sent_datetime, inclusive.
  - Results are sorted newest first, at most 5.
- `email.send_email` creates an outbox record: sender/recipient is the lower-cased recipient, sent_datetime is "now" (2023-11-30 00:00:00), and the body is stored verbatim. The recipient must be a single address; comma lists are rejected.
- `email.forward_email` sends the original body to the recipient with the subject `FW: <subject>`.
- `email.reply_email` sends to the original email's sender/recipient with the subject `Re: <subject>` (no prefix is added if it already starts with "Re:").
- `customer_relationship_manager.search_customers`:
  - At least one parameter is required.
  - Name, email and assignee match as case-insensitive substrings. Status and product match exactly after canonicalisation.
  - Date bounds are inclusive, and records with a null date fail a date bound.
  - Results are sorted by ID, at most 5, as documented.
- `customer_relationship_manager.add_customer` requires a name, an assignee and a status, and returns the new ID. The other fields are optional and stored as null when missing.
- Assignee emails (CRM `assigned_to_email`, task `assigned_to_email`) must be in the company directory. Customer emails only need an "@". Their domains have no TLD in the data.
- `project_management.search_tasks`:
  - At least one parameter is required.
  - Name and assignee match as substrings; list, board and due date match exactly after canonicalisation.
  - Results are sorted by ID, at most 200.
- `company_directory.find_email_address` returns every directory address whose local part contains all the words of the name, case-insensitively. It returns `[]` when nothing matches.
- `analytics.*_count` and `get_average_session_duration` return `{date: value}` for days that have data in [time_min, time_max]. Either bound may be omitted. Averages are unrounded floats.
- `analytics.traffic_source_count` returns 0 for days that have visits but none from the source.
- `analytics.get_visitor_information_by_id` returns the single matching row as a dict of strings, as in the docstring example.
- `analytics.create_plot` returns `plots/{time_min}_{time_max}_{value}_{plot_type}.png`. If plot_type is omitted, the path is `plots/{time_min}_{time_max}_{value}.png`, as in the docstring example.

## Grading (verifier.py) — general

- Grading is outcome-based. The verifier computes the set of acceptable end states from `pre` (never from hard-coded IDs). PASS only if the actual change set (post vs pre) equals one of them, with no collateral changes in emails, calendar, CRM or tasks.
- The final `answer` text is not graded, because every task's pass_means is about the database end state.
- Plots are ignored: creating one is a harmless artifact.
- Read-only tables are ignored.
- Reads, failed calls, and changes later undone are not penalised.
- The one exception concerns emails. A successful send/forward/reply recorded in the trace cannot be undone by deleting the outbox copy. FAIL if the trace has more successful send calls than there are new email records in post.
- Calendar events are compared by content (name, participant, start, duration), not by ID. Rescheduling by delete + re-create is therefore as good as `update_event`.
- CRM and task records are compared by ID. Deleting and re-adding a customer or task to "update" it fails.
- Records are read from `seed` and `new`, merged by ID. The reader also tolerates null records, deleted flags, `deleted` ID lists and rows stored as lists, in case another implementation produced the state.
- Value comparisons ignore case for emails and enumerations. List and board names also ignore `-`/`_`. Dates and datetimes are compared after parsing; durations as numbers.
- Created event and task names are compared on alphanumerics only, case-insensitive. So "catch-up", "Catch up" and "'catch-up'" all match.
- Email subjects are compared case- and punctuation-insensitively, after removing leading `Re:`/`FW:`/`Fwd:` prefixes. Replies and forwards may therefore carry any of these prefixes or none.
- An email's body must contain the requested text as a contiguous word sequence. Case, punctuation, whitespace and literal `\n` are ignored.
- Up to 30 extra words are allowed for a greeting or sign-off; forwards allow up to 80 extra words. Missing or changed words fail.
- A recipient field holding several addresses (if another implementation allows it) counts as one email to each address.
- A reply or forward made with `send_email` passes when the recipient, subject (with or without a prefix) and body match.
- A duplicate send, or a duplicate event or task, fails: the multiset must match exactly.
- People named by first name map to the directory address whose local part starts with that name, e.g. nia → nia.johnson@atlas.com.
- "Meeting(s)" means any calendar event.
- "Next"/"future" means start ≥ now.
- An unnamed weekday ("Friday", "Tuesday") is the upcoming one: 2023-12-01 and 2023-12-05.
- "Tomorrow" is 2023-12-01.
- "Next Friday" accepts both 2023-12-01 and 2023-12-08, because the phrase is genuinely ambiguous.
- "Last N days" is the window [now − N days, now]; for N=4 that starts 2023-11-26 00:00. The narrower reading that counts today as one of the N days is rejected, because it drops items that are less than N×24 h old.
- For email windows, emails time-stamped later on 2023-11-30 (after "now") are accepted either inside or outside the window.
- "Latest / most recent / last email": both the newest email and the newest one not after "now" are accepted. The data has emails stamped later on the current day.
- "Last week" means the previous calendar week, Mon 11-20 to Sun 11-26; the Sun 11-19 to Sat 11-25 week is also accepted. A rolling 7 days is not accepted.
- First/last/earliest ties: any one of the tied records is accepted.
- An ambiguous customer name that matches several records: any one, or all of them, is accepted.
- The free slot is the earliest start t in [09:00, 18:00 − duration] on the day, with t ≥ now, such that [t, t+duration) overlaps no existing pre-state event. The candidates are 09:00 and each event's end time.
- "First free slot from tomorrow" searches forward from 2023-12-01. If the first slot falls on a weekend, the first weekday slot is accepted too.
- "Earliest time I'm free tomorrow" looks at 2023-12-01 only. If there is no free slot, no meeting is expected.
- "Half-hour" and "30-minute" mean 30; "1.5 hour" means 90.
- When the user names an explicit time (multi_domain/020 at 12:00, multi_domain/044 at 15:30), the meeting is expected at that time even if it overlaps an existing event. It is inside 9-6, so no rule is broken.
- Conditional tasks: the condition is evaluated under every reasonable reading. If the readings disagree, the end state of either branch is accepted; if they agree, only that branch's.
- "Met with X in the last N days" means an event with X that started (or ended) inside [now − N days, now). Future events do not count.
- "If it's been longer than 10 days" since the last meeting: the time since the last meeting's start, since its end, or the calendar-date difference must exceed 10. A person never met counts as "longer".
- "Has X sent me emails in the past N days" uses inbox emails from X in [now − N days, …), with or without the after-now emails.
- "Overdue" means due_date < today and list ≠ Completed. A variant that also excludes In Review is accepted. A task due today is not overdue.
- Analytics conditions use daily values ("at any time since D" means some day ≥ D). "Less than" and "more than" are strict.
- Where the analytics data comes from, in order of preference:
  1. Real rows in the pre-state.
  2. The values the agent actually received in the trace (the matching analytics tool with `ok=true`). The condition is true if any observed day ≥ D satisfies it, and false if the calls' [time_min, time_max] ranges cover D..2023-11-29 and no day does.
  3. Otherwise, the env's synthetic rows. With these all five conditions are true.

## Grading — per-task readings

- calendar/001: delete the earliest event on 12-13. calendar/016: rename the latest event on 12-08 (any case).
- calendar/021: the first event with yuki on 12-04 moves 90 minutes later. Its name, participant and duration stay the same.
- calendar/030/038/039: delete the next event whose name equals the phrase (case-insensitive); fall back to "contains" only if none equals it.
- calendar/093: delete every event on or after now whose name is "Health & Wellness Expo".
- calendar/060/064/069: a meeting in [now − N days, now) means no change. Otherwise create a 30-minute meeting with the person at the first free slot from tomorrow; 060 names no meeting, so any name is accepted.
- calendar/071: delete Friday events that start before 12:00. The reading "end by 12:00" is also accepted; both give the same set here.
- calendar/078: cancel Tuesday events that start after 15:00 (≥ or >). An event ending exactly at 15:00 is not "after 3", so the expected result is no change.
- CRM "leads" (042, 047, 201's else-branch) means status = Lead, not every customer. 052 uses Qualified or Proposal; 063 uses Qualified.
- CRM 071/077/078 ("haven't responded to a proposal for X in N weeks"): status Proposal, product X, last_contact_date before today − N weeks (< or ≤ both accepted). Only the status changes, to Lost.
- CRM name tasks (004/008/009/019/039) act on the customer whose name matches exactly (case-insensitive). 039 changes `assigned_to_email` to sofia's address.
- email/014/017 delete inbox emails whose sender is the person, in the last-4-days window.
- email/028/051/071/096 send the given title and text to the person. The extra-words tolerance above applies.
- email/037/082/086 reply (or send with `Re:`) to the selected email's sender with the given text. 037 selects raj's latest email with that subject.
- email/049/054/056/068/069/072 forward the selected email(s), with their original body, to each named recipient. 072 means two emails, one to dmitri and one to yuki.
- multi_domain/020: the sender of the 10-19 email with that subject gets a 90-minute meeting at 2023-12-11 12:00 with the given name.
- multi_domain/044: no yuki emails since 11-28, so create "Catch up with yuki" on 2023-12-01 15:30 for 30 minutes.
- multi_domain/120/121: the assignee is whoever has the most Completed tasks on the "Front end" board (ties: any). The task is in Backlog on Front end, due next Friday.
- multi_domain/201: the true branch creates both the task (kofi, Backlog, Front end, next Friday) and the 30-minute meeting with kofi. The else branch sends the email and gives Sofia's status=Lead customers to kofi.
- project_management/033/034/035: all of the person's In Review tasks go to Completed.
- project_management/054/058: "currently/actively working on" means In Progress only. In Review tasks are not moved.
- project_management/045/048: reassign all of the person's In Progress tasks.
- project_management/072/073/078: "most urgent" is the non-Completed task with the earliest due date; overdue tasks are included and ties allow any one. Only its assignee changes.
- project_management/012/019: create exactly one task with the given name, assignee, list Backlog, board "Front end" and due date.

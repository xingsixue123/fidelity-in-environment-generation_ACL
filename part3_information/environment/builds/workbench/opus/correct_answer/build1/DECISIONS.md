# Interpretation decisions

## Environment (`env.py`)

### Data and state
- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states/`). The task→file map comes from `../pre_state_index.json`, falling back to an embedded copy. Files are looked up by basename inside the pre-states directory.
- "Now" is the date and time stated in the task prompt, embedded per task (2023-11-30 00:00:00 for all 60 tasks). No wall-clock time is used.
- `state()` keeps the pre-state structure. Seed rows are updated in place and removed when deleted. Created rows are appended to the table's `new` list with every column filled. Plot paths are appended to `plots_data.file_paths`. `analytics_data` and `directory_emails` are never changed.
- New IDs are 8-digit, zero-padded, and equal to the highest ID seen so far in the episode plus 1, so an ID is never reused after a deletion. This gives the first new event/task 00000300 and the first new email 00000500, as the reference answers expect.
- The pre-state carries only a row count and hash for analytics, so the env generates 1000 deterministic synthetic rows (dates 2023-09-01..2023-11-29, seeded PRNG). They are built to match every fact the reference answers reveal: daily visits between 6 and 21; average session duration of 15.3 on Oct 17, 41.86 on Nov 16 (the only day above 41), and 22.3, 20.3, 20.5 on Nov 27–29; and some days with zero engaged users. If a pre-state embeds real analytics rows, those are used instead.
- The directory is the 20 distinct `@atlas.com` addresses found in the pre-state, which matches the 20 rows the pre-state reports. If a pre-state embeds directory rows, those are used instead.

### Argument handling
- Parameter names, and which ones are required, come from each docstring (`tools.json` schemas are empty). An unknown argument is an error. `null` or an empty string counts as omitted. A list or dict value is an error. Numbers are converted to strings.
- IDs must match exactly as strings. A bare number such as "256" is not zero-padded to an 8-digit ID.
- Calls that return `ok=false` with a message: an ID that is not found, an invalid enum/date/email/duration, an invalid field name, a missing required argument, an unknown tool, a call made before `reset`, or an internal exception (the env never raises). A search with no matches is not an error: it returns `ok=true` with `[]`.
- Enum values are matched ignoring case, spaces, hyphens and underscores, then stored in canonical form (e.g. `won`→`Won`, `In progress`→`In Progress`, `front-end`→`Front end`, `search_engine`→`search engine`). Unknown values are an error.
- Email-address values (participant, recipient, assignee, customer email) are lowercased when stored. A recipient may be a comma- or semicolon-separated list; each address is validated and they are stored joined by ", ".
- Datetimes are accepted as `YYYY-MM-DD HH:MM[:SS]`, with either a space or `T` as separator, and stored as `YYYY-MM-DD HH:MM:SS`. `event_start` must include a time. A date-only `time_max`/`date_max` means the end of that day. Date fields also accept a datetime and keep only the date.
- `duration` must be a positive whole number of minutes. Accepted forms: `30`, `"30"`, `"30.0"`, `"30 minutes"`, `"1.5 hours"`.
- The env does not enforce the 9am–6pm rule or check for calendar conflicts. That rule is a user policy for the agent and is graded by the verifier.

### Tool semantics
- `calendar.search_events`: matching is case-insensitive. An event matches if the whole query is a substring of `event_name` or `participant_email`, or if every query word appears in name + email combined. An empty query matches every event. `time_min` is compared with the event's end and `time_max` with its start, both inclusive. Results are sorted by start time and capped at 5.
- `email.search_emails`: every query word must appear in subject + body + sender combined (case-insensitive). Date bounds are inclusive. Inbox and outbox are both searched. Results are sorted newest first and capped at 5.
- `email.get_email_information_by_id`: the documented fields `sender` and `sent_date` map to the stored `sender/recipient` and `sent_datetime`; the real column names also work. The result is keyed by the field name that was requested. If `field` is omitted, the whole record is returned (same for the calendar and task get-by-id tools).
- `email.send_email` creates an outbox row with `sent_datetime` = now.
- `email.forward_email` creates an outbox row with subject "FW: <subject>" and the original body.
- `email.reply_email` creates an outbox row to the original sender, with subject "Re: <subject>" (no second "Re:" if one is already there) and the given body.
- `customer_relationship_manager.search_customers`: text and enum filters are case-insensitive substrings; date bounds are inclusive. Results are ordered by ID and capped at 5. With no filters it returns the first 5.
- `project_management.search_tasks`: name and assignee are substring matches. `list_name` and `board` are substring matches that ignore case and spaces. `due_date` must match exactly. Results are ordered by ID and capped at 200. With no filters it returns the first 200.
- The update tools cannot change ID fields and validate new values the same way the create tools do. `add_customer` requires name, assignee and status; other fields default to `null`.
- `company_directory.find_email_address` does a case-insensitive substring match on the address, or checks that every word of the name appears in the address's local part (so "Sofia Santos" works). It returns a list, which may be empty.
- The analytics count tools return a per-day dict covering every day in the requested range that falls inside the data range; days without visits count as 0. The average tool leaves out days without visits and rounds to 2 decimals. `traffic_source` is optional; without it, all sources are counted.
- `analytics.create_plot` requires `value_to_plot`. Missing time bounds default to the data range. The path is `plots/{min}_{max}_{value}[_{type}].png`; `_type` is left out when no plot type is given, as in the docstring example. The path is recorded in `plots_data`.
- `analytics.get_visitor_information_by_id` returns every value as a string, as in the docstring example.

## Verifier (`verifier.py`)

### General rules
- Only the end state is graded, as every task's `pass_means` says. `trace` and `answer` are ignored, including the answers to questions folded into requests (e.g. "have I met with carlos?").
- The expected outcome is recomputed from `pre` for each task; no row IDs are hard-coded, so drifted pre-states are graded correctly.
- The calendar, email, CRM and task tables are compared by row content, ignoring IDs. `post` must equal `pre` with the required changes applied, plus created rows that match the required ones one-to-one. Any other change (an extra deletion, edit, email, event, task or duplicate) is a FAIL.
- None of these affect the verdict: `plots_data`, analytics, the directory, intermediate states, no-op updates, failed calls, read-only calls, or scratch rows that were created and then deleted.
- Deleting a row and recreating it with the required content counts the same as updating it in place.
- Comparisons ignore case and repeated whitespace. A literal `\n` counts as whitespace, curly quotes and dashes count as their straight forms, and `&amp;` counts as `&`. Names and subjects also ignore wrapping quotes and a trailing period. Enum values ignore spaces and hyphens. Dates, datetimes and durations are compared in canonical form.
- Changing other fields during a requested update (e.g. adding a CRM note) is a FAIL.
- Sending unrequested emails, such as cancellation notices, is a FAIL.
- First names are resolved to the directory address whose local part starts with that name.
- The verifier never raises. An unknown task or a malformed state is a FAIL.

### Emails
- Requested email text: the subject must match exactly after normalisation. The body must contain the requested text; added greetings and sign-offs are fine.
- Known limitation of that rule: extra text added to the body is not checked for meaning, so contradictory additions are not detected.
- Forwarding can use `forward_email` or `send_email`. Either way there must be a new outbox email to the recipient whose subject equals the original's (ignoring FW:/Fwd:/Re: prefixes) and whose body contains the original body.
- Replying can use `reply_email` or `send_email` to the original sender. The subject must equal the original's (a Re: prefix is optional) and the body must contain the reply text.
- An email sent to several recipients counts as one email per recipient, so "dmitri and yuki" can be done with one email or two.
- "Latest", "most recent" or "last" email means the highest `sent_datetime` among matching emails, including emails dated later on Nov 30: they are already in the inbox.
- "About 'X'" means the subject contains X. "From X" means an inbox email whose sender is X.
- "From the last 4 days" means sent at or after now − 4 days (Nov 26 00:00), so nadia's Nov 26 email must also be deleted.
- "Last week" (email/049) means the previous Monday–Sunday week (Nov 20–26). The rolling 7-day reading is accepted only when it finds emails.
- md/044 "sent me any emails in the past 2 days": inbox emails from yuki sent at or after now − 2 days. There are none, so the meeting is required.

### Calendar
- "First" / "last" meeting on a day: the earliest / latest start. "Last" also accepts the latest end. Ties accept any one of the tied events.
- "Next X meeting": the earliest event named X starting at or after now. Names are matched exactly, or by containment if nothing matches exactly. "All future X": every event named X that starts at or after now.
- "Friday" / "Tuesday" mean the upcoming Fri Dec 1 / Tue Dec 5. "Before 12" accepts either reading: starts before 12:00, or ends by 12:00. "After 3" means starts at or after 15:00 (strictly after is also accepted). That gives nothing to cancel on Dec 5.
- "Met with X in the last N days": an event with X that starts in [now − N days, now). sofia's Nov 27 meeting counts, so calendar/060 requires no change.
- "Been longer than 10 days" since meeting X: measured from the last event with X that starts before now, in whole days. Later meetings on Nov 30 have not happened yet: fatima was last met Oct 10, so the email is required; yuki was met 8 days ago, so no email.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow": the earliest start that is 09:00 or the end of an existing event, overlaps nothing, and ends by 18:00. Tomorrow this is 2023-12-01 13:00, and only that time is accepted. Only "from tomorrow" may roll over to later days (with or without weekends).
- Times the user states explicitly are honoured even when they overlap existing events (md/020 at 12:00 on Dec 11 for 90 minutes; md/044 Fri 15:30). "At 12" means noon and "at 3:30" means 15:30.
- A meeting name given by the user must match (after normalisation). calendar/060 gives no name, so any name is accepted.

### CRM
- "Leads" means CRM status Lead. "Qualified or in proposal" means status Qualified or Proposal.
- "Haven't responded to a proposal for <product> in N weeks": status Proposal, matching product, and `last_contact_date` ≤ today − N weeks (< is also accepted).
- A named customer is found by exact name. If several customers share the name, updating any one of them or all of them is accepted.

### Project management
- "Overdue": not Completed and `due_date` before today; a task due today is not overdue. So carlos has none (md/089 requires no change) and kofi and olga do.
- "Most urgent task": the earliest due date among non-Completed tasks. Ties accept any one.
- "Currently working on", "actively working on" and "in progress" all mean the In Progress list.
- "Next Friday", said on Thu 2023-11-30, means 2023-12-08 only.
- "Person with the most completed front end tasks": the most Completed tasks on the Front end board (nia). Ties accept any of the tied people.
- "Backlog task on the front-end board" means list Backlog and board Front end.
- project_management/012 and 019 ("add a new task") need a newly created task; editing an existing task with the same name does not count.

### Multi-domain
- Analytics conditions are evaluated on the same data the env serves: "since" a date is inclusive and runs to the end of the data. All five conditions are true.
- md/071: exactly one of the two emails is required. kofi has overdue tasks, so it is 'Overdue tasks'.
- md/201: both the task and the meeting are required (the "us" meeting's participant is kofi). Also doing the otherwise-branch email or CRM reassignment is a FAIL.

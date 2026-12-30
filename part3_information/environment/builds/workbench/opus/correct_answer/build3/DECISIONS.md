# Interpretation decisions

## State, time, data
- State keeps the pre-state layout: each table is `{"columns","seed","new"}`; updates edit the record in place, deletes remove it from `seed` (or `new`), creations append a full record (all columns, keys sorted like the seed records) to `new`.
- New IDs = highest ID in the table + 1, 8 digits, never reused within an episode (first new event/task 00000300, email 00000500, customer 00000200).
- "Now" is 2023-11-30 00:00:00 for every task (from the task text), embedded in env.py; no wall clock. New emails get `sent_datetime` = now.
- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's pre_states); the task -> file map is embedded (copy of pre_state_index.json), with the index one level up as fallback.
- The pre-state ships analytics only as `{"rows":1000,"sha256":...}`, so env.py synthesises 1000 deterministic rows (own splitmix64 PRNG, 2023-08-01..2023-11-29). These rows are never written into the state, which keeps the stub as is.
- The synthetic analytics reproduce every fact in the reference answers: 6–21 visits/day since Sep 18; average session 15.3 on Oct 17; 41.86 on Nov 16 (the only day > 41 since Oct 3); 22.3/20.3/20.5 on Nov 27/28/29; several days with 0 engaged users after Sep 10.
- Analytics rows use the docstring's string fields: date_of_visit, visitor_id "000".."999", page_views, session_duration_seconds, traffic_source, user_engaged ("True"/"False").
- The company directory (stub `rows: 20`) is the 20 @atlas.com addresses that occur in the pre-state, in sorted order. The sha256 could not be reproduced because the serialisation is unknown.
- If a state ever carries real analytics or directory rows as a list, those are used instead of the built-in data.

## Argument validation (tools.json has empty schemas; schemas are derived from the docstrings)
- All parameters are strings; ints and whole floats are converted to strings (e.g. duration=30); bool, list, dict, NaN and inf are rejected.
- Unknown argument names, or args that are not a JSON object, give ok=False with an error listing the allowed names.
- Arguments a tool cannot work without are required even where the docstring says "optional": ids, all create/update fields, send_email recipient/subject/body, reply body, forward recipient, find_email_address name, traffic_source, visitor_id, and all four create_plot arguments.
- An optional argument passed as null or "" counts as omitted; a required one gives "missing required argument".
- Dates must be exactly YYYY-MM-DD and datetimes exactly YYYY-MM-DD HH:MM:SS; anything else is an error that states the expected format.
- Enum values are matched case-insensitively, with '-' and '_' read as spaces, and stored canonically ("in progress"→"In Progress", "front-end"→"Front end", "won"→"Won").
- Email-address arguments must look like `x@y` (no TLD required, because CRM customer addresses have none) and are stored exactly as typed.
- 8-digit IDs given as shorter digit strings are zero-padded ("300"→"00000300"); visitor IDs are padded to 3 digits.
- duration must be a positive whole number of minutes, stored as an integer string.
- update_event, update_customer and update_task validate new_value against the chosen field's type (date, datetime, email, enum, minutes).
- Tools enforce no business rules (09:00–18:00 hours, overlaps, directory membership); that is the agent's job.

## Tool semantics
- An unknown ID gives ok=False with "Event/Email/Customer/Task/Visitor not found."; an unknown tool gives "unknown tool '<name>'"; an unexpected exception gives ok=False "internal error: ...", so the env never raises.
- calendar.search_events: every whitespace-separated query term must appear (case-insensitive) in event_name or participant_email. time_min is compared with the event's end and time_max with its start, both inclusive. Results are sorted by start, at most 5, `[]` if none. HTML entities are not decoded.
- email.search_emails: every query word must appear (case-insensitive) in subject, body or sender/recipient; date_min/date_max apply to the date part, inclusive; newest first; at most 5; `[]` if none.
- customer_relationship_manager.search_customers: name, customer_email and assigned_to_email are case-insensitive substrings; status and product_interest match exactly; date bounds are inclusive and records without the date are excluded; results ordered by customer_id, at most 5.
- project_management.search_tasks: task_name and assigned_to_email are substrings; list_name, board and due_date match exactly; ordered by task_id, at most 200.
- get_*_information_by_id returns `{field: value}`, or the whole record when field is omitted. Email field "sender" maps to sender/recipient and "sent_date" to sent_datetime (full datetime).
- send_email creates an outbox record: sender/recipient = recipient, sent_datetime = now.
- forward_email creates an outbox email to the recipient with subject "FW: <subject>" and the original body.
- reply_email creates an outbox email to the original sender/recipient with subject "Re: <subject>" (never doubled) and the given body.
- company_directory.find_email_address is case-insensitive: every token of the name (split on spaces and dots) must be a substring of the address's local part; a full address matches exactly; returns a list, possibly empty.
- Analytics per-day dicts contain only days with at least one visit in range; a missing time_min or time_max is unbounded; time_min > time_max is an error; averages are rounded to 2 decimals.
- engaged_users_count counts visits with user_engaged True; traffic_source_count counts visits from that source, per day.
- create_plot returns "plots/{time_min}_{time_max}_{value_to_plot}_{plot_type}.png" and appends it to plots_data.file_paths.

## Grading (verifier.py)
- PASS iff the end state is what the request requires; the trace and final answer are not used, since pass_means is defined on the end state.
- The expected state is computed from `pre` with task-specific logic, not hard-coded IDs; if `pre` is missing it is loaded via Env.
- Tables are compared as multisets with IDs ignored, so deleting and recreating an identical record counts the same as an in-place update.
- Normalisation before comparing: emails lowercased; enums compared ignoring case and '-'/'_'; names, task names, subjects and customer names compared as lowercase alphanumeric word sequences ("catch-up" == "Catch up"); dates and datetimes reformatted; durations compared as integers.
- Any change that was not asked for (extra or duplicate emails, unrequested notifications, extra updates or deletions) means FAIL.
- plots_data is ignored, since creating a plot is harmless.
- "Send … titled Y saying X": recipient must match exactly; subject must be the same words as Y; body must contain X's words in order (a greeting or signature around it is allowed).
- Reply: a new email to the original sender whose subject contains the original subject and whose body contains the reply text; reply_email and a manual send_email are both accepted.
- Forward: a new email to each recipient whose body contains the whole original body (word sequence) and whose subject or body names the original subject; forward_email and a manual "FW:" send_email are both accepted.
- When several records tie for "latest", "first", "most urgent" or "top assignee", any one of them is accepted.
- "Latest / most recent email" = the highest sent_datetime in the mailbox, even when it is later than the stated current time (amir → 00000188, olga → 00000206).
- "Email about 'X'" = the email's subject contains X; "latest about X" ranks those by sent_datetime.
- "Last N days" / "past N days" = from now − N×24h, which is Nov 26 00:00 for N=4; email/017 must therefore delete both 00000479 and 00000070.
- "Met with X in the last N days" = a past event (start < now) with X as participant that ends after now − N days; meetings later today do not count.
- "Longer than 10 days" since meeting = now − start of the last past meeting > 10 days (fatima 27 days → send email; yuki 8 days → do nothing).
- "Last week" = the previous Monday–Sunday (Nov 20–26).
- A bare weekday ("Friday", "Tuesday") = its next occurrence after today (Dec 1, Dec 5); "tomorrow" = Dec 1.
- "Next Friday" as a deadline = Friday of next week, 2023-12-08; Dec 1 is not accepted.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" = the earliest 30-minute gap tomorrow between 09:00 and 18:00 that overlaps no event, starting at 09:00 or at an event's end (2023-12-01 13:00).
- Explicitly requested times are taken literally even when they overlap other events (multi_domain/044 Fri 15:30; multi_domain/020 Dec 11 12:00).
- "First / last meeting on day D" is by start time; "push back by 1.5 hours" = start + 90 minutes with the duration unchanged.
- "Next <name> meeting" = the earliest event with exactly that name starting at or after now; "all future ones" = start ≥ now (past events must stay).
- "Before 12" = starts before 12:00; "after 3" = starts at or after 15:00.
- CRM "leads" = status Lead; "qualified or in proposal" = status Qualified or Proposal; "X's customers" = assigned_to_email is X.
- "Haven't responded to a proposal in N weeks" = status Proposal, matching product, last_contact_date ≤ today − N weeks; only the status changes, to Lost.
- Overdue = due_date before today and list not Completed; a task due today is not overdue.
- "Most urgent task" = the earliest due date among the person's non-Completed tasks.
- "In progress" / "actively working on" / "currently working on" = list In Progress; In Review is not included.
- "Person with the most completed front end tasks" = the assignee with the most Front end + Completed tasks (nia.johnson, 6).
- Analytics conditions use the tools' per-day values, with "at any time since D" meaning any day ≥ D. Results: 096, 109, 120, 121 and 201 are all true, so 201 = backlog task + meeting, with no email and no CRM change.
- A first name resolves to the @atlas.com address with that first name (e.g. "yuki" → yuki.tanaka@atlas.com).
- A meeting the user did not name (calendar/060) may have any name.
- Created events must match name, participant, start and duration; created tasks must match name, assignee, list, due date and board.
- Tasks where nothing qualifies (calendar/060, 078; CRM 042, 063, 071, 077; multi_domain/056, 089; PM 045, 058) pass only if the end state is unchanged.
- The verifier never raises: any exception, unknown task id, or malformed `post` gives FAIL.

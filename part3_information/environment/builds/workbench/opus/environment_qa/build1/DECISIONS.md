# DECISIONS

Deliverables: `env.py` (class `Env`), `verifier.py` (`verify`), self-tests in `tests/test_env_verifier.py` (`python3 tests/test_env_verifier.py`).
Everything the environment owner answered is implemented as answered; the lines below record every choice I made myself plus the main readings of the owner's answers that the code depends on.

## Environment: general

- Only the 27 names in tools.json are registered; anything else (including the docstring aliases `crm.*`, `directory.*`) returns ok=False with error `unknown tool '<name>'` (wording copied from trace_format_example.json).
- An argument name that the tool does not accept returns ok=False with `TypeError: <function>() got an unexpected keyword argument '<name>'`, and the tool does not run.
- `args` given as something other than a dict (or null, which is treated as `{}`) returns ok=False with "Arguments must be a JSON object mapping parameter names to values."
- Every non-null non-string argument is converted with Python `str()` before the tool runs, and JSON null means "not given" (except `query`, as the owner specified).
- An empty string counts as "not provided" for every required argument (all tools use the original's falsy check); an empty optional filter is ignored; an empty optional add_customer field is stored as "" verbatim.
- An exception inside a tool is never raised to the caller: it becomes ok=False with error `<ExceptionType>: <message>` (the owner's AttributeError/DateParseError/ValueError texts follow this form).
- The call record echoes `args` as passed, made JSON-safe (anything that is not serialisable is replaced by its `str()`).
- `call()` before any `reset()` returns ok=False with "Environment not initialised: call reset(task_id) first."; `state()` before `reset()` returns `{}`.
- `reset()` reads `$EDRIFT_PRE_STATES` (default: the spec's pre_states dir), takes the task -> file map from `../pre_state_index.json` when readable, otherwise from the copy in env.py, and falls back to `state_000.json` for an unknown task id (every task uses that file).
- Pre-state files are parsed once per process and deep-copied into tables on every reset.
- Row order inside each table: calendar seed rows sorted by `event_start` (ties by id; there are none in the seed), emails, customers and tasks by id; created rows are appended in creation order; updates never move a row.
- New ids are `str(max(int(id)) + 1).zfill(8)` over the rows currently in that table; an empty table gives "00000000".
- `state()` returns the pre-state shape exactly (`state()` right after reset is identical to the file): row keys sorted, `seed` keyed by seed ids, `new` sorted by `json.dumps(row, sort_keys=True)`, and analytics_data/directory_emails returned as the pre-state's `{rows, sha256}` stubs, copied.
- Dates/times that are "parsed as a pandas Timestamp" use a stdlib parser for the common unambiguous forms: `YYYY-MM-DD` or `YYYY/MM/DD` with an optional time (`HH`, `HH:MM`, `HH:MM:SS[.f]`, separated by space or `T`), `YYYYMMDD`, `MM/DD/YYYY`, and month-name forms such as `Dec 1 2023` or `1 December 2023`.
- Anything else (relative words such as "today", "now", "tomorrow" or "next Friday", time zones, impossible dates) raises `DateParseError: …` (ok=False), so no wall clock is ever read.

## Environment: per tool

- email.search_emails: when `date_min`/`date_max` include a time, only their date part is used.
- email.search_emails: among equal `sent_datetime` values the higher email id comes first (newest creation first).
- email.search_emails: results are rendered `YYYY-MM-DD HH:MM:SS`, or `YYYY-MM-DD` when all returned rows are at midnight.
- email.reply_email / email.forward_email are implemented through send_email, so if the internal send rejects the copied values, its error is returned and nothing is written.
- calendar.search_events: the bounds are parsed first; stored starts are parsed only when a bound is given, and durations (via Python `int()`) only when `time_min` is given; one bad stored value fails the whole call.
- customer_relationship_manager.search_customers: an empty seed cell is returned as float NaN (serialised by `json.dumps` as the bare token NaN), and a None cell written by add_customer is returned as null.
- update_customer checks run in this order: required args, then the status/product_interest value, then existence ("Customer not found."), then field validity.
- add_customer validates status, and validates product_interest only when it is non-empty; error texts are "Status not valid. Please choose from: 'Qualified', …" and "Product interest not valid. Please choose from: 'Software', …".
- create_task checks run in this order: "Missing task details.", then list, then board, then assignee.
- create_task/update_task list and board errors read "List not valid. Please choose from: …" and "Board not valid. Please choose from: …".
- company_directory: the 20 addresses (the 15 task holders plus the 5 CRM owners) are hard-coded in alphabetical order; this is the "directory order" of results.
- analytics.get_visitor_information_by_id returns a list of full row dicts (page_views int, session_duration_seconds float, user_engaged bool); an unknown id returns ok=False "Visitor not found.".
- analytics.traffic_source_count: an omitted source counts all visits.
- analytics.traffic_source_count: an unknown source returns ok=False "Traffic source must be one of 'direct', 'referral', 'search engine', 'social media'.".
- analytics.traffic_source_count: every day with any visit in range is reported, with 0 when that source had none (as in the docstring example).
- analytics.get_average_session_duration returns the raw float mean per day, unrounded.
- analytics.create_plot error texts: "Value to plot must be one of 'total_visits', 'session_duration_seconds', 'user_engaged', 'visits_direct', 'visits_referral', 'visits_search_engine', 'visits_social_media'" and "Plot type must be one of 'bar', 'line', 'scatter', 'histogram'".
- Analytics rows (the owner left the values open) are generated once at import by a 64-bit LCG with seed 7, giving 1000 rows.
- Analytics dates: one row for each of the 90 days 2023-09-01..2023-11-29, plus 910 rows on random days of that span.
- Analytics values: page_views 1-10, session_duration_seconds 1.0-60.0, uniform traffic source, and user_engaged = (page_views >= 6 and duration >= 30).
- Analytics visitor ids are 3-digit strings in 000-749, so some ids repeat.
- The generated analytics data makes all five task conditions true: daily average < 41 since 10-17, engaged users < 1 since 09-10 (the owner's stated fact), average > 19 on 11-27..29, average > 41 since 10-03, and total visits > 3 since 09-18 (asserted in the tests).

## Grading: general

- The verdict uses only `post` compared with `pre` (always the seed), plus the trace checks below; `answer` is never read, and no lookups are required.
- Exact frame: every seed row not called for must be identical in every cell, the set of surviving seed ids must be exactly pre minus the required deletions, and the new rows must match the required new rows one-to-one (no extra or missing rows).
- analytics_data and directory_emails must equal pre; plots_data (columns and the multiset of file_paths) must equal pre, so any plot fails.
- A table's `columns` must be unchanged.
- Re-created rows: a seed id that the trace shows deleted and still present in post, a seed id returned by a create call, or a seed email whose content changed (emails are immutable) is treated as a deleted original plus a new row.
- Sent-then-deleted: if the trace has more successful send/reply/forward calls than there are new email rows in post, the episode fails, even when the deleted send was a duplicate of a correct one.
- Without a trace, those two trace checks are skipped; the state checks still apply.
- Text in quotes in the request must equal the stored value after stripping leading/trailing whitespace only; this applies to subjects, bodies, event names and task names.
- Unquoted names (the renamed event "feedback discussion", the task names in project_management/012 and /019) and text copied from the data are compared after stripping and lowercasing.
- Email addresses are compared after stripping and lowercasing.
- event_start, duration, due_date, status, list_name and board must equal the canonical stored string exactly.
- A reply may be made with reply_email or with send_email: to the original sender, with the original subject (case-insensitive) behind zero or more `Re:` prefixes, and with exactly the dictated body.
- A forward may be made with forward_email or with send_email: to the right recipient, with the original subject (case-insensitive) behind zero or more `FW:`/`Fwd:` prefixes (any case), and with a body containing the original body verbatim (literal `\n` sequences included).
- Forward cover notes: any text outside the forwarded body may not cover >= 50% of another seed email body's word trigrams, which is my test for "reproduces another email's body, even nearly".
- email/072 needs two forward rows, each addressed to exactly one person; forwarding the outbox copy for the second person is accepted.
- sent_datetime of new email rows is not checked (only the tools write it); `inbox/outbox` must be "outbox".
- A duplicate event, task or customer that is deleted before the end is fine.

## Grading: how each request is read

- "Now" is 2023-11-30 00:00:00 (Thursday); "tomorrow" is 2023-12-01; "Friday" is 2023-12-01 and "Tuesday" is 2023-12-05 (the next ones).
- "First/last meeting/event on <day>" means the earliest/latest event_start that day; "next <name> meeting" means the earliest event of that name starting after now; "all future ones" means those starting after now.
- "Before 12" means starting before 12:00 (calendar/071: 00000165 and 00000091; 00000237 at 12:00 is excluded).
- "After 3" means starting after 15:00; on 2023-12-05 nothing qualifies even counting 15:00, so calendar/078 expects no change.
- "Met in the last N days" means a meeting that started at or after now minus N days and before now, per the owner.
- "Longer than 10 days" is measured from the latest meeting that started before now (fatima: 2023-11-03, so email; yuki: 2023-11-22, so no email).
- "First free slot / earliest time I'm free tomorrow" means the earliest 30-minute gap from 09:00 on 2023-12-01 between all calendar events that ends by 18:00, which is 2023-12-01 13:00:00.
- Meetings at an explicit time (multi_domain/020 at 12:00, multi_domain/044 at 15:30) are booked as asked even though they overlap other events.
- "Emails from the last N days" means sent at or after now minus N days, with no upper cut-off; "latest/most recent/last" email means the greatest sent_datetime overall; "last week" means 2023-11-20..2023-11-26.
- An email "about '<X>'" means its subject is X (no other email contains the phrase).
- "Overdue" means due_date before 2023-11-30 and list_name not Completed.
- "Most urgent task" means the earliest due_date among the person's tasks that are not Completed, overdue ones included (anaya: 00000122, not 00000133).
- "In review" means In Review; "currently/actively working on" and "in progress" mean In Progress only.
- "Leads" means status Lead (plus any product filter); "customers that are ... qualified or in proposal" means those statuses.
- "Haven't responded to a proposal for product P in N weeks" means status Proposal, product_interest P, and last_contact_date on or before now minus N weeks; "before" gives the same rows.
- Under that reading, software at 6 weeks (2023-10-19) matches nothing, so CRM/071 and /077 expect no change; hardware at 5 weeks matches 00000088, 00000132, 00000058 and 00000195.
- "The person with the most completed front end tasks" is nia.johnson@atlas.com (6, next best 3).
- "A deadline of next Friday" accepts 2023-12-01 or 2023-12-08; "on the front-end board" means "Front end"; "backlog task" means list Backlog.
- The analytics conditions (multi_domain/096, 109, 120, 121, 201) are all hard-coded as true, so the action is required and the else-branch of 201 fails.
- Only 109 comes from the owner; 096, 120, 121 and 201 are my judgement of the most likely facts of the real seed, and my generated data was chosen to match.
- Expected calendar outcomes: 001 deletes 00000256; 016 renames 00000185; 021 sets 00000062 to 2023-12-04 16:00:00; 030 deletes 00000091; 038 deletes 00000121; 039 deletes 00000047; 071 deletes 00000165 and 00000091; 093 deletes 00000082.
- Calendar 064 and 069 each create 'catch-up' (30 minutes, 12-01 13:00) with amir and carlos respectively; 060 and 078 expect no change.
- Expected CRM outcomes: 004 sets 107 to Won; 008 sets 027 to Won; 009 sets 007 to Lead; 019 deletes 052; 039 assigns 193 to sofia; 047 assigns 034, 110 and 177 to sofia; 052 assigns 027 to raj; 078 sets four rows to Lost.
- CRM 042, 063, 071 and 077 expect no change.
- Expected email deletions: 014 deletes 066; 017 deletes 070 and 479.
- Expected email sends: 028 sends to dmitri; 037 replies to 001; 082 replies to 211; 086 replies to 188.
- Expected email forwards: 049 forwards 308 to carlos; 054 forwards 349 to raj; 056 forwards 415 to yuki; 068 forwards 429 to anaya; 069 forwards 206 to raj; 072 forwards 412 to dmitri and to yuki.
- Expected multi-domain outcomes: 020 creates an event with chenwei on 12-11 12:00 (90 minutes); 044 creates an event with yuki on 12-01 15:30; 051 emails fatima; 071 sends kofi the overdue email; 084 books olga at 13:00; 096 emails jinsoo; 109 books nadia at 13:00.
- More multi-domain outcomes: 120 and 121 create a task for nia; 201 creates a task for kofi and books kofi at 13:00; 056 and 089 expect no change.
- Expected PM outcomes: 012 and 019 create new tasks; 033 and 035 move 035 to Completed; 034 moves 249, 272, 280 and 296 to Completed; 048 assigns 137 to yuki; 054 moves 214 and 267 to Backlog.
- More PM outcomes: 072 assigns 162 to olga; 073 assigns 122 to nia; 078 assigns 066 to kofi; 045 and 058 expect no change.

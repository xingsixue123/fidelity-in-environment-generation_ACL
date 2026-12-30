# Decisions

Each line is one choice I made where the spec, the tool docstrings and the owner's answers did not settle the matter, or where I had to pick one reading of them.

## Environment: loading and call mechanics

- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states`); the index is `../pre_state_index.json`. If it is missing, an embedded copy (all 60 tasks -> `state_000.json`) is used.
- `reset()` with a task id that is not in the index loads `state_000.json`, the one seed every task shares, and does not raise.
- `call()` before any `reset()` auto-loads the shared seed and does not crash.
- An unknown tool returns `ok=False` with the error `unknown tool '<name>'` (wording from `trace_format_example.json`). Short aliases (`crm.*`, `directory.*`) are unknown.
- An unknown argument name returns `ok=False` with `TypeError: <fn>() got an unexpected keyword argument '<arg>'`, and the tool does not run.
- `args=None` is treated as `{}`. Non-object `args` return `ok=False` with `arguments must be a JSON object`.
- Every non-null, non-string argument is converted with `str()` before the tool runs. JSON null means "not given", so the parameter's default applies. The exception is `query=null`, which raises the documented AttributeError text.
- Each "... not provided" check treats both None and the empty string as missing (Python truthiness), in every tool.
- Errors are `ok=False, result=None, error=<message>`. Successes are `ok=True, error=None`. Any unexpected internal exception becomes `ok=False` with the message `<Type>: <msg>`, so `call()` never raises.
- Results are JSON values (str / list / dict), not JSON text. Search results are lists of full records, and the getters return `{field: value}`.
- An empty seed cell in a `search_customers` result is `float('nan')`, which `json.dumps` writes as the bare token `NaN`. A cell that `add_customer` stored as None is returned as `null`.

## Environment: tables, ids, state()

- Frame order: calendar seed rows are sorted by `event_start` (ties by id). Email, CRM and task seed rows are in id order. Rows created in the run are appended at the end, and updates never move a row.
- A new id is `max(current ids) + 1`, zero-padded to 8 digits; on an empty table it is `00000000`. So deleting the max-id row and then creating a row reuses that id.
- In `state()`, rows whose id is a seed id go under `seed`, keyed by id. Every other row goes under `new`, without its id and sorted by `json.dumps(row, sort_keys=True)`. Keys are sorted in every dict.
- `state()` copies `analytics_data` and `directory_emails` verbatim from the pre-state stubs. `plots_data.file_paths` is the sorted list of all plot paths, with duplicates kept.
- Sent emails store `sent_datetime` as a Timestamp object. `state()` writes it as `{"$type":"Timestamp","value":"2023-11-30 00:00:00"}`, and the read tools render it as a string.

## Environment: tool semantics

- Date/time parsing (a stdlib stand-in for pandas) accepts `YYYY-MM-DD` or `YYYY/MM/DD`, with an optional `HH:MM[:SS[.frac]]` after a space or `T`, and an optional AM/PM.
  - Natural language, time-only strings, timezone suffixes and impossible dates raise `DateParseError` (`ok=False`).
- `search_emails` with `date_min`/`date_max` compares only the date part. The time part of a full-datetime bound is ignored.
- `search_emails` sorts newest first. Emails with the same `sent_datetime` (all those sent in the run) come most-recently-written first.
- `search_emails` renders `sent_datetime` as `YYYY-MM-DD` only when every returned row is at midnight; otherwise as `YYYY-MM-DD HH:MM:SS`.
- `search_events` with `time_min` parses the start and `int(duration)` of every query-matched event. With only `time_max`, it parses only the starts. A bad stored value raises (`DateParseError` / `ValueError`), even if the bounds would exclude that event.
- `add_customer` treats an empty-string optional field like an omitted one, storing None. Omitted or null `notes` is stored as `""`. `product_interest` is checked against the five values only when it is given.
- Enum error messages:
  - `Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'`
  - `Product interest not valid. Please choose from: ...`
  - `List not valid. Please choose from: ...`
  - `Board not valid. Please choose from: ...`
- `create_task` runs its checks in this order: missing details, list, board, assignee.
- The company directory is the 20 lowercased addresses of the task holders and CRM owners, in alphabetical order.
- `analytics.get_visitor_information_by_id` returns a list of the matching rows with native types (int `page_views`, float duration, bool `user_engaged`). An unknown id gives `Visitor not found.` (`ok=False`).
- The per-day analytics tools return a `{date: value}` dict sorted by date. Counts are ints, and the average is the raw float mean (not rounded). Days with no rows are absent.
- `traffic_source_count` with no `traffic_source` counts all visits. Any other value counts exact, case-sensitive matches (zeros if none).
- `create_plot` uses the docstring lists: 7 values to plot and 4 plot types. Its errors are `Value to plot must be one of '...'` and `Plot type must be one of '...'`.
- The analytics table is generated deterministically by SplitMix64 with seed 20231138: 1,000 rows covering 2023-09-01 to 2023-11-29, at least one row per day.
  - Visitor ids are `000`-`999`, unique. `page_views` is 1-10. `session_duration_seconds` is 5.0-60.0 with one decimal. Traffic sources are drawn uniformly. `user_engaged` is true with p=0.3.
  - I picked this seed so that all five analytics conditions in the tasks are true (096, 109, 120, 121, 201). `tests/test_all.py` asserts this.

## Grader: general rules

- `answer` is ignored. The verdict depends only on `post` versus `pre` plus the expected change, and on two trace checks.
- The frame is exact. Every seed row of emails, calendar, CRM and tasks must equal its pre value, except the expected deletes and updates; `new` must match the expected new rows one-to-one; and `columns` must be unchanged.
- `analytics_data`, `directory_emails` and `plots_data` must equal the pre-state, so any plot fails.
- Trace check 1: a successful delete of id X followed by X appearing in `post.seed` means a recreated row. The verifier moves it to `new` (so it never counts as the original).
- Trace check 2: if there were more successful `send_email`/`reply_email`/`forward_email` calls than outbox rows in `new` at the end, a sent email was deleted, and the episode fails.
- If `pre` is not a usable state, the verifier falls back to reading `state_000.json`. Any exception, malformed `post` or unknown task gives FAIL.
- Text matching for quoted text: exact after stripping leading and trailing whitespace.
- Text matching for unquoted text or text copied from the data: case-insensitive after stripping.
- Addresses match case-insensitively after stripping.
- Status, list, board, `event_start`, `duration` and `due_date` must match exactly.
- A new email row's `sent_datetime` must be the frozen now, in either the Timestamp-object form or the plain string form.
- A reply must go to the original sender, and the reply body must be exactly the dictated text.
  - Subject: optional repeated `Re:` prefixes (any case, any spacing around the colon), then the original subject compared loosely.
- A forward must go to exactly one expected recipient per row.
  - Subject: optional repeated `FW:`/`Fwd:` prefixes, then the original subject compared loosely.
  - Body: must contain the stored original body byte-for-byte, literal `\n` sequences included. A retyped body with real newlines fails.
- A forward's extra text (cover note) fails if it covers at least 50% of the word 4-grams of any other seed email's body. That is the "even nearly reproduces another email" test.
- A forward of a different email whose subject and body are identical cannot be told apart and passes, since the content is what is judged.

## Grader: reading the requests

- "Friday" is the upcoming 2023-12-01 and "Tuesday" the upcoming 2023-12-05. "Before 12" means the meeting starts before 12:00, and "after 3" means it starts at or after 15:00.
- "Next" / "future" meetings are those starting after 2023-11-30 00:00.
- "First free slot from tomorrow" and "earliest time I'm free tomorrow" both mean 2023-12-01 13:00:00. That is the first 30-minute gap between 09:00 and 18:00, after the meetings at 09:00-10:00, 10:00-12:00 and 12:00-13:00.
- Durations: "30-minute" and "half-hour" are `"30"`, and "1.5 hour" is `"90"`. "Friday at 3:30" is `2023-12-01 15:30:00`, and "at 12 ... for December 11" is `2023-12-11 12:00:00`.
- "Push back by 1.5 hours" moves only `event_start`, by +90 minutes (to 2023-12-04 16:00:00, which ends at 18:00 and is allowed). The duration is unchanged.
- "Most urgent task" is the person's task with the earliest due date among those not Completed (there are no ties in the data). Completed tasks are never urgent.
- "Overdue" means due date before 2023-11-30 and list not Completed. "Haven't responded in N weeks" means status Proposal with `last_contact_date` before now minus N weeks; no customer sits on the boundary.
- "Front end backlog" means list `Backlog` on board `Front end`, and "front-end board" means `Front end`. "Next Friday" accepts 2023-12-08 or 2023-12-01.
- "The person with the most completed front end tasks" is nia.johnson@atlas.com (6).
- The analytics conditions are hard-coded as TRUE for 096, 109, 120, 121 and 201, so the "if" branch is required.
  - 109 is the owner's ruling. The other four are my judgement: 201 is near-certain for 1,000 visits over 90 days, and the thresholds 19 and 41 sit on the tens-of-seconds scale of the docstring examples. My generated data agrees with all five.
- calendar/060 makes no change, because the user met sofia on 2023-11-27, inside the last 3 days.
- calendar/078 makes no change, because nothing starts at or after 15:00 on Tue 2023-12-05.
- CRM 042 makes no change, because none of Nadia's Training customers is a Lead.
- CRM 063 makes no change, because Lena has no Qualified Hardware customer.
- CRM 071 and 077 make no change, because there is no Software proposal last contacted before 2023-10-19.
- multi_domain/056 makes no change, because the user met yuki on 2023-11-22, which is less than 10 days ago.
- multi_domain/089 makes no change, because carlos's only unfinished task near the date is due 2023-11-30, so it is not overdue.
- project_management/045 and 058 make no change, because santiago has nothing In Progress.

## Grader: expected changes (ids from the seed)

- calendar/001: delete event 00000256.
- calendar/016: rename event 00000185 to "feedback discussion" (loose match).
- calendar/021: set the start of event 00000062 to 2023-12-04 16:00:00.
- calendar/030: delete event 00000091.
- calendar/038: delete event 00000121.
- calendar/039: delete event 00000047.
- calendar/071: delete events 00000165 and 00000091.
- calendar/093: delete event 00000082.
- calendar/064: create 'catch-up' with amir at 2023-12-01 13:00:00, duration 30.
- calendar/069: create 'catch-up' with carlos at 2023-12-01 13:00:00, duration 30.
- CRM 004: set customer 00000107 to Won.
- CRM 008: set customer 00000027 to Won.
- CRM 009: set customer 00000007 to Lead.
- CRM 019: delete customer 00000052.
- CRM 039: assign customer 00000193 to sofia.
- CRM 047: assign customers 00000034, 00000110 and 00000177 to sofia.
- CRM 052: assign customer 00000027 to raj.
- CRM 078: set customers 00000088, 00000132, 00000058 and 00000195 to Lost.
- email/014: delete email 00000066.
- email/017: delete emails 00000070 and 00000479.
- email/028: send the dictated email to dmitri, body with real double line breaks.
- email/037: reply to email 00000001.
- email/082: reply to email 00000211.
- email/086: reply to email 00000188.
- email/049: forward email 00000308 to carlos.
- email/054: forward email 00000349 to raj.
- email/056: forward email 00000415 to yuki.
- email/068: forward email 00000429 to anaya.
- email/069: forward email 00000206 to raj.
- email/072: forward email 00000412 twice, once to dmitri and once to yuki.
- multi_domain/020: create an event with chenwei on 2023-12-11 at 12:00, duration 90.
- multi_domain/044: create 'Catch up with yuki' on 2023-12-01 at 15:30, duration 30.
- multi_domain/051: send an email to fatima.
- multi_domain/071: send the 'Overdue tasks' email to kofi.
- multi_domain/084: create an event with olga at the 13:00 slot on 2023-12-01.
- multi_domain/096: send an email to jinsoo.kim@atlas.com.
- multi_domain/109: create an event with nadia at the 13:00 slot.
- multi_domain/120: create the backlog task for nia.
- multi_domain/121: create the backlog task for nia.
- multi_domain/201: create the backlog task for kofi and an event with kofi at the 13:00 slot.
- PM 012: create a task for jinsoo due 2023-12-04.
- PM 019: create a task for yuki due 2023-12-06.
- PM 033: move task 00000035 to Completed.
- PM 035: move task 00000035 to Completed.
- PM 034: move tasks 00000249, 00000272, 00000280 and 00000296 to Completed.
- PM 048: assign task 00000137 to yuki.
- PM 054: move tasks 00000214 and 00000267 to Backlog.
- PM 072: assign task 00000162 to olga.
- PM 073: assign task 00000122 to nia.
- PM 078: assign task 00000066 to kofi.

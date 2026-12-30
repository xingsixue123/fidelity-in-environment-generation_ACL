# Decisions

Interpretation choices, one per line. Where the owner's answers settle a point, the code follows them, and the entries below marked (owner) restate them. Everything else is my own call.

## Environment: loading, state, call()

- Pre-states are read from `$EDRIFT_PRE_STATES` (default: the spec's `pre_states`). The task→file map comes from `../pre_state_index.json` when present, otherwise from a copy in env.py. All 60 tasks map to `state_000.json`.
- `reset()` with a task id that is not in the index loads `state_000.json`. A `call()` or `state()` before any `reset()` also loads `state_000.json`.
- Internally each table is one ordered frame. `state()` puts rows whose id was in the loaded seed under `seed` (keys sorted), and every other row under `new` without its id, sorted by canonical JSON (owner).
- Seed calendar events are kept in start-time order (ties broken by id). Emails, customers and tasks are kept in id order. Created rows are appended at the end (owner).
- An empty seed cell is held as a NaN marker. `state()` writes it as null, and `search_customers` returns it as a float NaN (which `json.dumps` prints as the bare `NaN` token). A None written by `add_customer` comes back as null (owner).
- Seed `sent_datetime` stays the plain string from the pre-state. Emails written in the run hold a Timestamp, which `state()` writes as `{"$type":"Timestamp","value":"2023-11-30 00:00:00"}` (owner).
- `analytics_data` and `directory_emails` are reported as the pre-state `{rows, sha256}` stubs, copied verbatim. `plots_data` is `{"columns":["file_path"],"file_paths":sorted(paths)}`, with duplicates kept (owner).
- `call()` returns `{"tool","args","ok","result","error"}`, where `args` is a deep copy of the arguments as given. Any exception becomes ok=False with an `"<Type>: <message>"` error, so `call()` never raises.
- An unknown tool gives the error `unknown tool '<name>'` (wording from trace_format_example.json). Only the 27 registered names are accepted, so `crm.` and `directory.` aliases are unknown tools (owner).
- An unknown argument name gives `TypeError: <tool>() got an unexpected keyword argument '<name>'`, ok=False, and nothing runs. Args that are not a JSON object (dict) are rejected the same way.
- Every non-null non-string argument goes through `str()` before the tool runs (`30`→"30", `30.0`→"30.0", `True`→"True", lists and dicts to their repr). null means "not given", except for `query`, where null raises the AttributeError message (owner).
- Every result is checked with `json.dumps` before it is returned. Read tools return Python lists/dicts, write tools return message strings, and create tools return the new 8-digit id string.
- A new id is `str(max(current ids)+1).zfill(8)` for its table, so the first new id is 00000300, 00000500, 00000200 or 00000300 (events, emails, customers, tasks). Deleting a table's max-id row and then creating a row gives that id back (owner).
- The clock is frozen at 2023-11-30 00:00:00. Only the email write tools use it (owner).

## Environment: date parsing

- "pandas Timestamp" parsing is emulated with a fixed list of strptime formats: ISO with or without seconds, `T` separator, `YYYY/MM/DD`, `YYYY-MM`, `%B %d, %Y`, `MM/DD/YYYY`, 12-hour `%I:%M %p`. A trailing `Z` or `+HH:MM` is dropped and the value treated as naive. Anything else gives `DateParseError: Unknown datetime string format, unable to parse: <value>`.
- An empty-string `time_min`/`time_max` (search_events) or `date_min`/`date_max` (search_emails) is treated as not given. Only a non-empty unparseable value raises.
- In `search_emails`, a `date_min`/`date_max` that has a time part is compared on its date part only (inclusive, against the date of `sent_datetime`).

## Environment: email tools

- `search_emails` ties on `sent_datetime` (all emails sent in the run share 00:00:00) are broken by putting the later-written row first.
- `search_emails` renders `sent_datetime` as "YYYY-MM-DD" when every returned row is at midnight, otherwise as "YYYY-MM-DD HH:MM:SS" (owner).
- An empty cell counts as an empty string in the `search_emails` text blob.
- `get_email_information_by_id`: `sent_date` and `sent_datetime` return the full "YYYY-MM-DD HH:MM:SS" text, and `sender` reads the `sender/recipient` column. The value is keyed by the name the caller used (owner).
- On the id-based tools (getters, deletes, `reply_email`, `forward_email`, updates), an empty-string id counts as "not provided", just like null.

## Environment: calendar, CRM and PM tools

- `update_event`/`update_customer`/`update_task` treat an empty-string `new_value` as not provided (the same falsy check as null), so a cell cannot be blanked through an update.
- `search_events` matches with an uppercase substring test on `event_name` or `participant_email` and returns the first 5 rows in frame order (owner).
- With a time bound, `search_events` first parses every matched event's start (and, with `time_min`, its integer duration), so one bad stored value breaks the whole call (owner).
- `add_customer`: an empty string for an optional field is treated as omitted (stored as None), except `notes`, whose default is "".
- `add_customer` validates `status` and also `product_interest` (when given) against their enums. The status message is `Status not valid. Please choose from: 'Qualified', ...`; the product message is `Product interest not valid. Please choose from: 'Software', ...`.
- `update_customer` check order: missing arguments, then the status/product_interest value, then "Customer not found.", then "Field not valid. ..." (field validity after existence, as in update_event/update_task).
- `create_task` check order: missing details, then list (`List not valid. Please choose from: 'Backlog', ...`), then board (`Board not valid. Please choose from: 'Back end', ...`), then assignee. `update_task` uses the same messages, before the existence check (owner order).
- The assignee check in `create_task`/`update_task` is against the lowercased assignees of the tasks currently in the table (owner).

## Environment: directory

- `company_directory` is the 20 colleague addresses (the 15 task holders plus the 5 CRM owners) in alphabetical order. I could not reproduce the stub's sha256, so I couldn't recover the original order. First names are unique, so the order never changes a result.

## Environment: analytics

- The analytics table is generated deterministically by `random.Random(20231130)`.
  - Rows: 1,000 across 2023-09-01..2023-11-29, at least one visit per day.
  - `visitor_id`: "000".."999" in date order.
  - `page_views`: 1–10.
  - `session_duration_seconds`: whole-number floats from 5.0 to 60.0.
  - `traffic_source`: weighted 35/25/20/20 over search engine, direct, social media and referral.
  - `user_engaged`: `page_views >= 4 and duration >= 40`, about 26% of visits.
- The seed was chosen so that all five analytics conditions are true (owner: 109 is true). On a fresh state:
  - multi_domain/096: some day since 2023-10-17 has an average session duration below 41.
  - multi_domain/109: 2023-09-10 has 0 engaged users.
  - multi_domain/120: the averages for 11-27..11-29 are 31.7 / 28.5 / 33.8, all above 19.
  - multi_domain/121: 6 days since 2023-10-03 average above 41.
  - multi_domain/201: every day since 2023-09-18 has more than 3 visits.
- The per-day tools filter `date_of_visit` by plain string `>=`/`<=` and return `{date: value}` sorted by date, with zero counts included for days that have visits (owner).
- `get_average_session_duration` returns the unrounded mean.
- `traffic_source_count` without a source counts all visits per day. An unknown source gives the error `Traffic source must be one of 'direct', 'referral', 'search engine', 'social media'`.
- `get_visitor_information_by_id` returns the list of matching rows (owner: "the rows"), with values as strings like the docstring example ("3", "10.0", "False"). No match gives the error `Visitor not found.`.
- `create_plot` returns `plots/{min}_{max}_{value}_{type}.png`. The error messages are `Value to plot must be one of 'total_visits', ...` and `Plot type must be one of 'bar', 'line', 'scatter', 'histogram'`, both listing the docstring values.

## Grading: frame and matching rules

- Expected outcomes are hard-coded per task, worked out from the seed (owner: `pre` is always the seed). The verifier still diffs against the `pre` it is given.
- The frame is exact for the four writable tables:
  - Every seed row not in the task's delete or update set must equal `pre` in every column.
  - Expected deletions must be absent.
  - Updated rows must match the expected values in the named cells and equal `pre` in every other cell.
  - The created rows (`new` plus any seed-keyed id not in `pre`) must match the expected new rows one-to-one.
- The read-only stubs must equal `pre`, and `plots_data.file_paths` must equal `pre`'s list (empty), so any plot fails.
- Trace check 1: a successful delete of a seed id that the task does not delete fails the episode. This catches delete-and-recreate, including when the id comes back.
- Trace check 2: more successful send/reply/forward calls than expected emails fails, even if the extras were deleted. A missing or non-list trace is not penalised; the end state then decides alone.
- Deleting a created event, task or customer during the run is free (owner).
- The final answer is never read (owner).
- Quoted dictated text (event names, task names, subjects, bodies) must equal the quote after `strip()`. Unquoted names (calendar/016 "feedback discussion", the task names in PM/012 and PM/019) and subjects copied from data are compared after `strip().lower()` (owner).
- Email addresses (participant, assignee, recipient) are compared after `strip().lower()`, and must be the bare address: no display name, no second address.
- Enum values, `event_start` ("YYYY-MM-DD HH:MM:SS"), `due_date` ("YYYY-MM-DD") and duration ("30" or "90") must be exact canonical values. An integer 30 is accepted as equal to "30"; "30.0" is not (owner).
- Email rows are judged on `inbox/outbox` ("outbox"), `sender/recipient`, `subject` and `body`. `sent_datetime` is written by the tool and not judged.
- Reply check: the recipient is the original's sender. The subject, after removing any repeated `Re:` prefixes (any case or spacing), equals the original subject case-insensitively. The body equals the dictated text exactly: no quoted original, no signature.
- Forward check: the recipient is right, and the subject, after removing repeated `FW:`/`Fwd:` prefixes, equals the original subject case-insensitively.
- Forward body: it must contain the original body verbatim, including the literal `\n` sequences. Whatever remains after removing the original is a cover note, and it may not "nearly reproduce" another seed email's body.
- "Nearly reproduce" means at least 60% of that body's word trigrams appear in the note (with the note at least half that body's length). Bodies identical to the original are not counted as "another email".

## Grading: per-task readings (all relative to 2023-11-30 00:00; "tomorrow" = 2023-12-01)

- "First free slot from tomorrow" / "earliest time I'm free tomorrow" is 2023-12-01 13:00:00, for 30 minutes (Dec 1 has events 9–10, 10–12, 12–13, 13:30–14, 14:30–15, 15–17).
- "Next X meeting" is the earliest X event starting after now: 030 deletes 00000091, 038 deletes 00000121, 039 deletes 00000047 (the event name "team evaluation"). 093 deletes all future Health & Wellness Expo events: 00000082 only.
- 001: the first meeting on Dec 13 is 00000256. 016: the last event on Dec 8 is 00000185, renamed. 021: 00000062 moves 14:30 → "2023-12-04 16:00:00" with its duration kept.
- 071: "Friday before 12" = events on 2023-12-01 starting before 12:00 (00000165, 00000091).
- 078: "Tuesday after 3" = events on 2023-12-05 starting at or after 15:00. There are none (the last one ends at exactly 15:00), so nothing changes.
- 060: sofia met on 2023-11-27 (within 3 days), so no change. 064 and 069: no meeting with amir in 4 days or carlos in 7, so each gets a "catch-up" event with that person at 13:00 tomorrow.
- A meeting later on 2023-11-30 is in the future and does not count as having met (owner). 051: fatima last met 2023-11-03, more than 10 days ago, so the email is sent. 056: yuki last met 2023-11-22, so no email.
- 044: yuki sent nothing since 2023-11-28, so "Catch up with yuki" is booked for 2023-12-01 15:30:00, 30 minutes.
- 020: the 2023-10-19 email 00000452 is from chenwei.zhang, so the event is "2023-12-11 12:00:00", duration "90".
- "Overdue" = due_date < 2023-11-30 and list ≠ Completed (owner). Kofi and Olga have overdue tasks; Carlos does not (his earliest is due 11-30). So 071 sends the "Overdue tasks" email, 084 books the meeting, and 089 changes nothing.
- "Most urgent task" = the non-Completed task with the earliest due date. 072: 00000162 → olga. 073: 00000122 → nia. 078: 00000066 → kofi. All unique.
- "In review" = list "In Review". "In progress", "currently/actively working on" = "In Progress" only (owner).
- 033/035: 00000035 → Completed. 034: 00000249, 272, 280, 296 → Completed. 054: 00000214, 267 → Backlog. 048: 00000137 → yuki. Santiago has nothing In Progress, so 045 and 058 change nothing.
- PM/012 and PM/019 each create a Backlog task on the "Front end" board for jinsoo (due 2023-12-04) and yuki (due 2023-12-06). Existing tasks with the same name do not matter.
- 120/121: the person with the most completed Front end tasks is nia.johnson (6). "Next Friday" accepts 2023-12-08 or 2023-12-01 (owner).
- 201 (true branch): a Backlog/Front end task "Improve total visits" for kofi, plus "Discuss total visits" with kofi at 13:00 tomorrow. The false branch (email plus Sofia's six leads to kofi) is encoded but not selected.
- CRM: "X's leads" = X's customers with status Lead (owner). 042: Nadia has no Training lead, so no change. 047: 00000034, 110, 177 → sofia. 052: Nadia's Consulting customers that are Qualified/Proposal: 00000027 → raj.
- CRM 063: Lena has no Qualified Hardware customer, so no change.
- CRM 071/077/078: "Haven't responded to a proposal in N weeks" = status Proposal, the product named, and last_contact_date before 2023-11-30 minus N weeks.
  - Software, 6 weeks (cutoff 2023-10-19): none, so 071 and 077 change nothing.
  - Hardware, 5 weeks (cutoff 2023-10-26): 00000058, 088, 132, 195 → Lost. No date sits on the boundary.
- CRM 004/008/009/019/039 act on the single customer with that exact name.
- Email: "from the last N days" = sent at or after now − N days, with no upper cut-off (owner). 014 deletes 00000066; 017 deletes 00000070 and 00000479.
- "Latest/most recent" email = the greatest sent_datetime, including emails stamped later on 11-30 (owner). "About 'S'" = subject equals S (no other email contains S).
  - Forwards: 054 → 00000349, 056 → 00000415, 068 → 00000429, 069 → 00000206, 072 → 00000412.
  - Replies: 037 → 00000001, 082 → 00000211, 086 → 00000188.
- 049: "last week" = Mon 2023-11-20..Sun 2023-11-26, so nia's 00000308 is forwarded to carlos (owner).
- 072: two separate outbox rows, one to dmitri and one to yuki. A combined recipient string fails, and forwarding the outbox copy ("FW: FW: …") is fine (owner).

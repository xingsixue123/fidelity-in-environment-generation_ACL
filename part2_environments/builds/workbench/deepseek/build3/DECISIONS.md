# Interpretation decisions

## State and lifecycle
- The generated tool schemas label almost every parameter "optional"; logically essential arguments (IDs, names, recipients, start times, etc.) are still treated as required.
- `reset(task_id)` loads the mapped pre-state, deep-copies it, and parses "now" from the embedded task-id map (all supplied tasks: `2023-11-30 00:00:00`).
- The state file's `seed` mapping holds existing records; records created during an episode are appended to `new` as full row objects.
- Updates mutate the row in `seed` (or in `new` if it was created this episode); deletes remove it from either; `state()` returns both containers unchanged in shape.
- New IDs are `max(existing numeric id) + 1`, formatted as eight zero-padded digits, and are never reused within an episode.
- `state()` is a deep copy and keeps the pre-state's top-level keys and per-table `columns`/`new`/`seed` structure.
- `EDRIFT_PRE_STATES` is read at reset time; the index is looked for in that directory and one level up, with `state_000.json` as the final fallback.
- No wall clock, network or non-pre-state files are used.

## Derived data
- `directory_emails` is reconstructed from every `@atlas.com` address present in the four mutable tables; "First Last" names are derived from local parts.
- `find_email_address` is case-insensitive and matches all query words against derived full, first or last names, returning a sorted deduplicated list.
- `analytics_data` contains only a row count and SHA-256 in the supplied states, so a deterministic synthetic table is generated with the digest as PRNG seed.
- The synthetic analytics table spans 2022-12-01 through 2023-11-30; fixed rows guarantee low/high session durations, zero engaged-user days and a day with more than three visits.
- Visitor IDs are `000`-`999`; analytics values are stored as strings as in the tool examples.

## Analytics tools
- Date ranges are inclusive at both ends and every calendar date in the range appears in aggregate results, including zero-count days.
- A date with no analytics rows has count `0` and average session duration `0.0`.
- `get_visitor_information_by_id` returns the earliest matching row as a dict and errors if no visitor matches.
- `total_visits_count`/`engaged_users_count`/`traffic_source_count`/`get_average_session_duration` accept omitted bounds and default to the data's min/max date.
- Average session duration is rounded to two decimal places.
- `create_plot` records `plots/{min}_{max}_{value}[_{plot_type}].png`; the type suffix is omitted when `plot_type` is absent (matching the tool example).
- Traffic sources, plot values and plot types are validated against the documented enums.

## Calendar tools
- Calendar times use `YYYY-MM-DD HH:MM:SS`; ISO `T` and minute-only forms are also accepted and normalized.
- Duration is a positive whole number of minutes and is stored as a string.
- `search_events` matches all query words against name+participant combined, applies `time_min` to the event end (inclusive) and `time_max` to the event start (inclusive), sorts by start then id, and returns at most five.
- `get_event_information_by_id` with no field returns the whole event; with a field returns `{field: value}` and rejects unknown fields.
- Creating an event requires name, participant email, start and duration; missing data is an error.
- "First/last event on a date" means minimum/maximum start time, with event id as a deterministic tie-breaker.
- "Next named meeting" means the earliest event at or after the task's current time whose name contains the phrase.
- "Met with X in the last N days" counts events at or after `now - N days` and at or before `now`.
- "First free slot from tomorrow" searches working days from tomorrow, 09:00-18:00, in 30-minute steps, and requires a gap with no overlap.
- Weekend days are skipped when searching for a free slot.
- "Friday" and "Tuesday" mean the next occurrence after the current date.
- "Before 12" means start strictly before 12:00; "after 3" means start strictly after 15:00.
- "All future" health-and-wellness-expo events means start at or after the current time.

## CRM tools
- Statuses, products, task lists and boards are matched case-insensitively and stored in their canonical spelling.
- Board aliases such as "Front End", "front-end" and "frontend" normalize to "Front end".
- `search_customers` matches name/email words case-insensitively, requires exact enum values after normalization, applies inclusive date bounds, sorts by id, and returns at most five.
- Adding a customer requires name, assignee and status; optional fields default to `None` when omitted.
- In "Nadia's/Lena's leads", "leads" means customers whose status is exactly `Lead`.
- "Customers interested in X and qualified/proposal" uses the exact product/status predicates.
- "Haven't responded to a proposal for X in N weeks" means status `Proposal`, matching product, and `last_contact_date <= now - 7*N days`.
- Empty target sets from those predicates are legitimate no-op tasks.

## Email tools
- New sent, replied and forwarded messages are outbox rows whose `sender/recipient` is the recipient; `sent_datetime` is the task's current time.
- Reply recipients are the original inbox sender; reply subjects get a `Re:` prefix unless already prefixed.
- Forward recipients are supplied; forward subjects get a `Fwd:` prefix unless already prefixed and the body is the original body.
- `search_emails` requires every query word to occur somewhere in subject+body+sender, applies inclusive sent-date bounds, sorts newest first, and returns at most five.
- Email `get` maps the documented field names `sender` and `sent_date` to the stored `sender/recipient` and `sent_datetime` values.
- "Last N days" for email means sent at or after `now - N days` (no upper time bound, so all of the current date counts).
- For the 4-day email deletions the verifier also accepts excluding the boundary date, since both 96-hours and four-calendar-date readings are reasonable.
- "Last week" means the previous Monday-through-Sunday calendar week.
- "Latest/most recent email" means maximum `sent_datetime`, including messages later on the current date.
- Email bodies and subjects are compared with whitespace collapsed and case ignored by the verifier.

## Project tools
- Task list names and boards are canonicalized as with CRM.
- `search_tasks` uses word matching on task name and exact normalized values for the other fields, sorts by id, and returns at most 200.
- Creating a task requires name, assignee, list, due date and board.
- "Overdue" means due date strictly before today and list other than `Completed`.
- "Most urgent task" means the non-completed task with the earliest due date, with id as tie-breaker.
- "Currently working on"/"in progress" means list exactly `In Progress`.

## Grading
- The verifier requires the requested outcome and rejects extra additions, deletions or field changes in the affected domains.
- Unrelated domains must remain unchanged, except that `plots_data` changes are ignored as harmless read/analysis side effects.
- Conditional analytics tasks first use matching analytics tool results from the trace; if absent they recompute from the pre-state (or the deterministic synthetic table).
- For `>41`/`>19` session-duration conditions, zero averages from empty days are ignored.
- "Next Friday" for task deadlines accepts either the upcoming Friday or the Friday one week later.
- Free-slot tasks require the exact first 09:00-18:00 slot computed from the pre-state calendar.
- No-op tasks pass only when the relevant domain is genuinely unchanged.
- Status/name/board/list/email comparisons in the verifier are case-insensitive; durations are compared numerically.
- `verify` wraps every check in a catch-all and returns `FAIL` rather than raising.

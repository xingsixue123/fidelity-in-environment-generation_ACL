# Environment and Verifier Decisions

## State and data
- Pre-states are loaded from `EDRIFT_PRE_STATES` (default spec `pre_states` dir), preferring `pre_state_index.json` one level up and falling back to the embedded 60-task map; every reset deep-copies the parsed state.
- State keeps the pre-state structure exactly: each mutable domain has `columns`, `seed` (id -> record), and `new` (creation-ordered list of full record dicts); created records are appended to `new`, and update/delete mutate records in place or remove them.
- Generated IDs are 8-digit strings one past the maximum numeric ID in the domain (calendar/project start at `00000300`, CRM at `00000200`, email at `00000500`) and are not reused within an episode.
- Deterministic "now" is `2023-11-30 00:00:00`, taken from the task prompts; new outbox emails use that timestamp.
- The analytics dataset is synthesized deterministically inside `env.py` (1000 visitor rows over 2023-09-01..2023-11-29, 6-21 visits/day, exact reference averages 15.3/41.86/22.3/20.3/20.5, and one zero-engaged day) because the pre-state stores only row count and hash; the `analytics_data` summary in state is left untouched.
- The directory is reconstructed as the 20 employees (`first.last@atlas.com`) observed across all seed data; the `directory_emails` summary in state is left untouched.
- `plots_data.file_paths` records each distinct plot path returned by `analytics.create_plot`.

## Argument validation and normalization
- Required versus optional arguments follow the tool descriptions; unknown arguments, wrong JSON types, missing required fields, invalid enums/dates/emails/durations, and unknown IDs return `ok=False` with an error string and never throw.
- Enum values are accepted case-, space-, underscore-, and hyphen-insensitively and canonicalized to the documented spelling (`Front end`, `In Progress`, `Won`, `Software`, etc.).
- Dates accept `YYYY-MM-DD` or ISO datetime forms; calendar event starts are stored as `YYYY-MM-DD HH:MM:SS`; date-only calendar `time_max` values are treated as `23:59:59` and date-only `time_min` values as `00:00:00`.
- Numeric IDs passed as integers or without leading zeros are normalized by zero-padding to 8 digits before lookup; missing IDs return `ok=False`.
- Durations accept positive numeric strings or numbers and are stored as canonical numeric strings; non-positive or non-numeric durations are rejected.
- Search queries are HTML-unescaped, case-folded, and punctuation-normalized; calendar query tokens must all occur in event name or participant email, while email query words must all occur across subject, body, or sender.
- Calendar `search_events` treats `time_min` as an inclusive lower bound on event end and `time_max` as an inclusive upper bound on event start, sorts ascending by start, and returns at most 5 events.
- Email `search_emails` filters sent date inclusively, sorts newest first, and returns at most 5 emails.
- CRM `search_customers` uses substring matching for names/emails, exact case-insensitive email for assignee, inclusive date bounds, ID-ascending order, and returns at most 5 records.
- Project `search_tasks` uses token-substring matching for task names, exact case-insensitive email for assignee, canonical enum matching, exact due date, ID-ascending order, and returns at most 200 tasks.
- Directory lookup matches every query token as a substring of name or email and returns sorted email addresses (empty list when none match).
- By-id information tools return the full record when `field` is omitted and `{field: value}` when supplied; email fields `sender`/`sent_date` alias stored `sender/recipient`/`sent_datetime`.
- Email sending creates an outbox record to the recipient; replying creates an outbox record to the original sender with `Re: <subject>`; forwarding creates an outbox record to the given recipient with `Fwd: <subject>` and the original body verbatim.
- CRM optional fields omitted on add are stored as JSON null; project creation requires all five documented arguments; calendar creation requires event name, start, and duration.
- Delete/update/send/reply/forward return the documented confirmation strings; create tools return the new ID string; `create_plot` returns a path under `plots/`.
- `create_plot` omits the `plot_type` filename segment when not supplied (matching the documented example) and includes `_{plot_type}` when supplied.
- Analytics count/average tools return per-day dictionaries keyed `YYYY-MM-DD` for dates in the requested range clamped to the dataset span, filling every date in that span (average rounded to 2 decimals); `get_visitor_information_by_id("000")` matches the documented example row.

## Verifier grading
- Grading is end-state only: `trace` and `answer` are ignored because every task's `pass_means` specifies that the workplace database end state is what matters.
- Unrelated top-level domains must remain identical to pre-state; dynamic domains are compared after canonicalizing case, punctuation, whitespace, email case, ISO dates/times, numeric durations, and documented enums.
- Any extra added, deleted, or modified record outside the expected change set fails; a harmless no-op update that leaves the canonical state unchanged passes.
- The no-action tasks (`calendar/060`, `calendar/078`, `customer_relationship_manager/042`, `customer_relationship_manager/063`, `customer_relationship_manager/071`, `customer_relationship_manager/077`, `multi_domain/056`, `multi_domain/089`, `project_management/045`, `project_management/058`) require the entire state to remain unchanged.
- Date windows: "last N days" means the inclusive date range `today - N days` through `2023-11-30`; "last week" means the previous Monday-Sunday (`2023-11-20`..`2023-11-26`); "tomorrow"/"Friday" is `2023-12-01`; "next Friday" is `2023-12-08`; "next Tuesday" is `2023-12-05`.
- "Next" calendar meetings are the earliest matching event starting at or after now; "first/last event on a date" are chronological by start time; "before 12" means start before 12:00 and "after 3" means start after 15:00.
- "First free slot" and "earliest time free tomorrow" use a 30-minute slot within 09:00-18:00 on `2023-12-01`, avoiding existing events, which resolves to `13:00-13:30`.
- Meeting-history checks count only events starting at or before now unless a window is asked for; email-history checks similarly use seeded/outbox messages with dates in the stated window.
- "Overdue" means a non-Completed task assigned to the person with `due_date < 2023-11-30`; "actively/currently working on" means tasks in `In Progress`; "most urgent" is the earliest `due_date` among non-Completed tasks (task ID tie-break).
- Stale proposals use `status == "Proposal"`, matching product, and `last_contact_date <= today - weeks` inclusive (`2023-10-19` for 6 weeks, `2023-10-26` for 5 weeks).
- Forwarding is accepted whether produced by `email.forward_email` or an equivalent sent email to the same recipient whose subject retains the original subject and whose body contains the original normalized body.
- Replies are accepted when the outbox email targets the original sender, retains the original subject (e.g. `Re: ...`), and matches the requested reply body after whitespace/case/punctuation normalization.
- Literal backslash-n sequences in seed email bodies and real newlines in task text are treated equivalently when comparing bodies.
- Task/event/customer names are compared case- and punctuation-insensitively; assignee/participant/recipient emails are compared lower-case; durations numerically; due dates as ISO dates.
- Analytics branch outcomes in the verifier are fixed to true for `multi_domain/096`, `109`, `120`, `121`, and `201`, matching the deterministic synthesized dataset and reference outcomes.
- `multi_domain/201` requires the true branch only (create the Kofi task and meeting, no email or CRM changes).
- For conditional tasks, expected records are derived from pre-state using the rules above (e.g., filtering Nadia/Lena leads, Fatima/Luis review tasks, latest email, most urgent task), so exact expected IDs come from the loaded pre-state rather than being hardcoded.

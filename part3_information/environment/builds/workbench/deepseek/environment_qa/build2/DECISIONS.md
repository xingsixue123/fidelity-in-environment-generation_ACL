# Interpretation decisions

## Environment / tools
- Fixed clock: every written email gets `sent_datetime` `2023-11-30 00:00:00`; no tool reads the wall clock.
- Pre-states are loaded from `EDRIFT_PRE_STATES` (default spec `pre_states`); the index is read from the parent directory, with a `state_000.json` fallback.
- `state()` reports `analytics_data` and `directory_emails` only as their pre-state `{rows, sha256}` stubs and never exposes the internal rows.
- Snapshots order `seed` keys by id and `new` rows by canonical JSON content; id columns are omitted from `new`, and NaN/empty seed cells become JSON null.
- Row identity and creation order are preserved internally; `seed` vs `new` classification follows whether the current id is an original seed id, so a new row reusing a deleted max seed id appears under `seed` with its id included.
- New ids are `max(current ids) + 1` zero-padded to 8 digits per table; deleting a non-maximum id never frees it, while deleting the maximum id allows its immediate reuse.
- Created email rows always encode `sent_datetime` as `{"$type": "Timestamp", "value": "2023-11-30 00:00:00"}` even if they reuse a deleted seed id and appear under `seed`.
- Non-null, non-string arguments are converted with Python `str()` before every tool runs; null remains None and required arguments treat both None and empty strings as missing.
- Unknown tools and unknown argument names return `ok=False` with an error and perform no write; docstring short aliases (`crm.*`, `directory.*`) are rejected.
- `calendar.create_event` requires name, participant, start and duration in that order, stores all values verbatim except lowercased participant email, and validates neither format, overlap, working hours nor duplicates.
- `calendar.update_event` checks missing args, then event existence, then field validity; it stores duration/start verbatim and lowercases participant email.
- `calendar.search_events` uses whole-query case-insensitive substring matching in name or participant, parses only query-matched events when time bounds are supplied, and uses end >= time_min and start <= time_max.
- Calendar seed rows are held in ascending `event_start` order for search truncation, created events are appended in creation order, and updated events keep their position.
- Calendar/email/analytics date-time bounds accept ISO-like `YYYY-MM-DD`, optional `HH:MM[:SS]`, optional fractional seconds, space or `T`, and reject impossible dates and natural-language dates with `DateParseError`.
- `email.search_emails` compares date bounds by calendar date inclusive; a full datetime bound uses only its date part.
- `email.search_emails` sorts matches newest first and breaks equal `sent_datetime` ties by descending `email_id`; it renders date-only timestamps only when every returned row is at midnight.
- Email bodies, subjects and newlines are stored verbatim; `forward_email` copies the original body unchanged with `FW: ` plus the original subject.
- `email.get_email_information_by_id` accepts stored column names plus `sender` and `sent_date` aliases, returning the value under the requested key.
- `company_directory.find_email_address` uses the 20 seeded atlas.com addresses in sorted alphabetical order and matches `lower(name)` as one substring of the whole address; no match is `ok=False`.
- CRM seed null cells are NaN internally (returned as bare NaN in `search_customers`), whereas omitted optional `add_customer` fields are stored as None (returned as null) and omitted notes as `""`.
- CRM text filters are case-insensitive substrings that never match null/NaN cells; date bounds are plain string comparisons; empty filters are ignored and no-filter calls fail.
- `update_customer` checks missing args, then status/product enum validity, then existence, then field validity; it lowercases `assigned_to_email` and `customer_email`.
- `add_customer` and `create_task` reject non-canonical status/product/list/board values with fixed error messages; `create_task` and `update_task` validate assignees against the live set of task assignees.
- `project_management.update_task` validates list/board/assignee values before existence, then checks existence before the generic invalid-field error.
- `search_customers`, `search_tasks` and `search_events` return `ok=True` with `[]` when nothing matches; result row limits are 5 for customers/events/emails and 200 for tasks.
- Analytics uses a deterministic 1,000-row table covering 2023-09-01 through 2023-11-29 (11-12 rows per day), with visitor ids 000-999 and per-day session averages kept between about 22 and 39.
- Analytics day grouping returns every day that has at least one visit in the date range; `engaged_users_count` and `traffic_source_count` include zero days, while an omitted traffic source counts all visits.
- `analytics.get_visitor_information_by_id` returns a list of matching row dicts with integer page_views, float session durations and boolean engagement; an unknown id returns `[]`.
- `analytics.create_plot` validates start, end, value and plot type in that order, writes no file, appends the exact `plots/{min}_{max}_{value}_{type}.png` path, and reports all paths sorted with duplicates.

## Grading / verifier
- Verification ignores the final `answer` text and assumes `pre` is the seeded state; expectations are fixed ground-truth end states rather than inferred from the trace or analytics reads.
- The frame is exact for all four databases, read-only analytics/directory stubs and plots; extra, missing or changed data fails, while the `new` row ordering is treated as a multiset.
- Quoted dictated text is compared exact after trimming outer whitespace; unquoted or data-copied names/addresses are compared case-insensitively after trimming, while status, list, board, dates, starts and durations require canonical stored values.
- Reply/forward emails composed with `send_email` are accepted with repeatable `Re:` or `FW:`/`Fwd:` subjects; reply body must equal the dictated body and forward body must contain the source body verbatim plus only a non-copied cover note.
- `email/072` requires two separate outbox rows, one per recipient; forwarding the first outbox copy for the second recipient is accepted.
- Next-Friday due dates accept either `2023-12-08` or `2023-12-01`; all other due dates, starts and durations use the single canonical value.
- “Most urgent task” (PM 072/073/078) means the earliest due date among tasks whose `list_name` is not `Completed`.
- “Haven't responded to a proposal in N weeks” (CRM 071/077/078) means status `Proposal`, matching product, and `last_contact_date` at or before now minus N weeks: no Software matches, four Hardware customers move to Lost.
- “On Friday” (calendar/071) is the upcoming 2023-12-01; “Tuesday” (calendar/078) is 2023-12-05; “first free slot tomorrow” is a 30-minute slot inside 9:00-18:00 on 2023-12-01, earliest 13:00.
- Fixed analytics outcomes used by the verifier: 096 true (email), 109 true (meeting), 120 true (task), 121 false (no change), 201 true (task plus meeting).
- No-change tasks pass on an unchanged end state regardless of lookups or refusal; trace replay fails any run-created email that is later deleted and any expected-surviving seed row that is deleted at any point.
- Duplicate non-email creations deleted before the end are allowed; sent-then-deleted emails, duplicate surviving rows, extra plots and read-only changes fail.
- In-place updates are required for record changes; deleting and recreating a look-alike seed record fails even if it recovers the same id.

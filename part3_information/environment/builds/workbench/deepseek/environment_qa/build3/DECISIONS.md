# Decisions

## Simulator semantics
- "Now" is the fixed naive timestamp `2023-11-30 00:00:00`; every email written in an episode receives that timestamp and the clock never advances.
- State snapshots expose every table as `{columns, seed, new}`, keep seed rows keyed by id, omit the id column from `new` rows, and sort `new` rows by canonical JSON text.
- Created-record ids are `max(current numeric id)+1` zero-padded to 8 digits; deleting a table's current maximum row allows the next create to reuse that id, and that row is reported under `seed` with its id because the id is a seed id.
- Calendar seed rows are kept in `event_start` order for searches, in-place updates preserve a row's frame position, and newly created rows are appended to the frame.
- Customer and task searches use the seed table's stored id order followed by rows created during the run, with no re-sorting.
- Non-string non-null tool arguments are converted with Python `str()` before the tool runs; `None` stays `None`.
- Required arguments treat both `None` and the empty string as missing; optional string/list filters treat both as absent.
- Read, search, getter and analytics results are returned as native JSON-serialisable lists/dicts (not JSON-encoded text).
- In `search_customers`, seed cells that were empty are returned as `float("nan")` (serialised as the bare token `NaN`), while `None` values stored by `add_customer` are returned as `None` (`null`), matching the owner's distinction.
- Getters `get_*_information_by_id` return a single-key dict using the caller's requested field name; email `sender` aliases `sender/recipient` and `sent_date` aliases the full datetime string.
- `email.search_emails` sorts matches by `sent_datetime` descending and breaks equal-timestamp ties by `email_id` descending; it renders midnight-only result timestamps as `YYYY-MM-DD` and mixed timestamps as `YYYY-MM-DD HH:MM:SS`.
- `calendar.search_events` matches the whole query as a case-insensitive substring of either the event name or the participant email, without splitting terms, and returns the first five rows in frame order.
- `calendar.search_events` parses time bounds with a strict standard-library parser accepting date-only, space or `T` separators, and optional seconds; date-only bounds mean midnight.
- A matching event with an unparseable stored `event_start` raises a `DateParseError` message when time filtering is used, and a non-integer stored duration raises a `ValueError` message when `time_min` is used.
- `email.search_emails` parses `date_min`/`date_max` strictly and compares their date parts inclusively against the date part of `sent_datetime`; if a full datetime is supplied, its date part is used.
- CRM search date bounds are plain string comparisons and JSON nulls/empty cells never satisfy a bound.
- Analytics per-day tools compare `time_min`/`time_max` literally as strings against `date_of_visit`, include zero counts for dates present in the date-filtered data, and return `{}` when no dates are in range.
- For `analytics.traffic_source_count`, an omitted or empty `traffic_source` means no source filter (counts all visits), while a non-empty unmatched source yields zero counts for dates in range.
- The analytics table is a deterministic 1,000-row table covering every day from `2023-09-01` through `2023-11-29`, with visitor ids `000`-`999` and 11-12 visits per day.
- Analytics condition outcomes implied by that table are: `multi_domain/096` true (send email), `multi_domain/109` true (book meeting, fixed by the owner), `multi_domain/120` true (create task), `multi_domain/121` false (no change), and `multi_domain/201` true (create task and book meeting).
- `analytics.get_visitor_information_by_id` returns one row dict because visitor ids are unique; an unknown id returns `ok=False` with `Visitor not found.`.
- `analytics.get_average_session_duration` returns the unrounded arithmetic mean float for each day.
- `analytics.create_plot` validates arguments in the owner-specified order, includes the full allowed-value lists in the two enum error strings, stores duplicate paths, and `state()` reports `file_paths` sorted.
- `company_directory.find_email_address` matches the lowercased name as one substring against each address and returns matches as a list in alphabetical address order.
- `customer_relationship_manager.add_customer` treats only `None`/omitted optional fields as `None` (null), while an explicitly supplied empty string is stored as an empty string; omitted/null `notes` is stored as `""`.
- The `project_management` assignee validation set is recomputed from the lowercased assignees of tasks currently present in the table, so deleting all of someone's tasks removes them as a valid assignee.
- Enum error wording not fixed by the owner is chosen as `List name not valid. Please choose from: ...`, `Board not valid. Please choose from: ...`, and `Product interest not valid. Please choose from: ...`.
- Unknown tool calls return `unknown tool '<name>'`; unknown argument names return a non-mutating `ok=False` error naming the first offending argument.
- A getter's field-validity check happens after the record-existence check; `update_event` checks existence before field validity, `update_task` checks existence before field validity, and `update_customer` validates status/product-interest values before existence.

## Task interpretations
- `calendar/060` is a no-op because Sofia has meetings on 2023-11-27 inside the inclusive last-3-days window; the future 2023-11-30 Sofia event is ignored.
- `calendar/064` and `calendar/069` create a 30-minute `catch-up` at 2023-12-01 13:00:00, the first free 30-minute slot within 9am-6pm tomorrow.
- `calendar/071` deletes the 2023-12-01 09:00 and 10:00 events (before noon) but not the 12:00 event.
- `calendar/078` is a no-op because next Tuesday 2023-12-05 has no meeting starting after 15:00.
- `calendar/093` deletes only the future 2023-12-14 Health & Wellness Expo.
- CRM tasks `042`, `063`, `071`, and `077` are no-ops because no customers match the requested owner/status/product/age filters (in particular, no Software `Proposal` customer has a `last_contact_date` older than six weeks).
- "Haven't responded to a proposal for N weeks" means `status == "Proposal"`, the requested product interest, and `last_contact_date` older than 7*N days before 2023-11-30; this selects four Hardware customers for `078`.
- Project tasks `045` and `058` are no-ops because Santiago has no `In Progress` tasks, and `054` moves only Jinsoo's two `In Progress` tasks (not `In Review`).
- "Most urgent task" for `project_management/072`, `/073`, and `/078` means the incomplete (not `Completed`) task with the earliest `due_date`, selecting ids `00000162`, `00000122`, and `00000066` respectively.
- `multi_domain/051` sends the email because Fatima's last past meeting was 2023-11-03 (the 2023-11-30 meeting is in the future), while `multi_domain/056` is a no-op because Yuki was met on 2023-11-22 (fewer than 10 days ago).
- `multi_domain/071` sends the overdue-task email because Kofi has unfinished tasks due before 2023-11-30; `multi_domain/084` books the meeting for the same reason with Olga.
- `multi_domain/089` is a no-op because Carlos's only unfinished task is due 2023-11-30 and is not overdue at the 00:00 clock.
- `multi_domain/096` sends the email, `multi_domain/120` creates the backlog task for Nia, `multi_domain/121` is a no-op, and `multi_domain/201` creates the task for Kofi and books the meeting.
- For `multi_domain/120` and `/201`, `next Friday` due dates `2023-12-01` and `2023-12-08` are both accepted by the verifier.
- For `email/049`, "last week" is the previous calendar week Monday 2023-11-20 through Sunday 2023-11-26.
- For `email/069` and `email/086`, "latest"/"most recent" uses the greatest `sent_datetime` among all emails with no 00:00 cutoff.
- For `email/072`, two separate outbox rows are required (one per recipient); forwarding the outbox copy with a doubled `FW:` prefix is accepted.
- Unquoted task/event text is compared case-insensitively with surrounding whitespace ignored; quoted dictated text (subjects/bodies) is compared case-sensitively with only outer whitespace ignored; copied source subjects are compared case-insensitively with outer whitespace ignored.
- For replies, an optional repeated `Re:` prefix is accepted and the dictated body must match exactly after trimming outer whitespace.
- For forwards, an optional repeated `FW:`/`Fwd:` prefix and a cover note are accepted only when the original source body appears verbatim and the extra text does not contain or closely resemble another seed email body (sequence ratio < 0.75).

## Verifier and grading
- The verifier judges only the end state plus trace checks for extra/deleted email sends and delete-then-recreate operations; the final answer and read-only trace calls are ignored.
- A task whose correct outcome is "change nothing" passes unchanged even with no tool calls or reads.
- Analytics, directory and plot tables must remain byte-for-byte equal to the pre-state; any unrequested plot fails.
- Email rows must be outbox rows with timestamp `2023-11-30 00:00:00`; surviving seed emails must match the pre-state exactly.
- Any successful email send/reply/forward call beyond the expected number of new email rows fails, catching sent-then-deleted and duplicate sends even when the final state looks right.
- Deleting a pre-seed calendar, CRM or task id and later creating a row that receives that same id fails, enforcing update-in-place even when the final row looks identical.
- Failed tool calls in the trace are ignored and never fail an episode.
- Duplicate event/task/customer rows created and fully deleted during the episode are ignored; duplicate emails are never forgiven.
- New-row comparison in the verifier is order-insensitive by canonical JSON, while seed dictionaries and all cells are compared exactly (with the documented text normalisations and next-Friday alternatives).

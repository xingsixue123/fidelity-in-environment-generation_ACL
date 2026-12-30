# Interpretation decisions

## Tool simulator

- `reset` reads the index beside `EDRIFT_PRE_STATES` and resolves its paths from that parent directory, with a same-folder filename fallback.
- A failed/unknown `reset` leaves an empty state; all later calls return errors rather than raising.
- The simulated clock is fixed at `2023-11-30 00:00:00`, the time in every supplied task; wall-clock time is never read.
- Existing records live in `seed`; created records are appended ID-less to `new`, while allocated IDs are tracked internally for subsequent reads, updates, and deletes.
- New IDs are eight digits and one greater than the largest currently allocated numeric ID, so deleting the highest ID permits its reuse, as in the examples.
- `state()` is a deep copy and all tool results are JSON-serialisable; tabular/list/dict tool results are JSON strings to match the graded traces.
- Unknown tools, unknown/missing arguments, wrong argument types, malformed dates, invalid fields/enums, and missing records return `ok=False` without mutating state.
- Arguments marked optional are genuinely optional for searches; record creation, deletion, update, send, reply, and forward require the fields needed to perform the operation despite some docstrings saying “optional.”
- Omitting `field` on an information-by-ID call returns the full record; field aliases `sender`, `recipient`, and `sent_date` are supported for email.
- Email addresses are normalised to lowercase on writes; email/name/product/status/list/board filtering is case-insensitive.
- Status, product interest, list name, and board writes accept case variants and `front-end`; stored values use the canonical spelling in `tools.json`.
- Calendar durations accept a string or a positive integral number and are stored as strings of minutes.
- Calendar searches require every query term in the combined name/participant text and use inclusive overlap filtering (`event_end >= time_min`, `event_start <= time_max`).
- Calendar results sort by start time then ID and are capped at five.
- Email searches require every query term in the combined subject/body/sender text, use inclusive whole-day date bounds, sort newest first, and cap results at five.
- CRM text filters use substring matching for customer name/email, exact matching for other fields, inclusive date bounds, last-contact-descending order, and a five-row cap.
- Project task-name filtering is substring matching; other filters are exact, results sort by due date then ID, and the cap is 200.
- Directory lookup is case-insensitive substring matching against the 20 names represented by their email local parts, in the reference directory order.
- Sending creates an outbox record; replying preserves the subject and replies to `sender/recipient`; forwarding prefixes `FW: ` and copies the original body exactly.
- New email timestamps use the reference JSON representation `{"$type":"Timestamp","value":"2023-11-30 00:00:00"}`.
- Plot creation validates its value/type and appends `plots/{start}_{end}_{value}_{type}.png`; omitted range/value/type default to the full available period, total visits, and line.
- The pre-state omits all raw analytics rows and raw directory rows, so the directory is reconstructed from the 20 observed employee addresses and analytics cannot be fully reconstructed.
- The known total-visits aggregate for 2023-11-20 through 2023-11-29 is reproduced exactly from the supplied traces.
- For task-relevant analytics ranges, engaged-users and average-duration calls expose deterministic threshold anchors (engaged 0 on 2023-09-10; duration 42 on 2023-10-03, 40 on 2023-10-17, and 20 on 2023-11-27).
- Visitor-level and traffic-source analytics return a missing-data error because their underlying rows are absent rather than inventing records.

## Verifier

- Grading is task-specific and based on the requested final state, not on whether the final answer claims success; `answer` is ignored.
- Correct no-op conditional tasks pass with reads only or an empty trace.
- A required final mutation needs successful write-call evidence in the same domain; merely supplying a corrected `post` state with no write call fails.
- Successful create/send/reply/forward/delete counts must equal the corresponding final additions/removals, rejecting extra operations even when later calls hide their final-state effects.
- Read calls, failed calls, and idempotent updates do not invalidate an otherwise correct episode; non-idempotent collateral state changes do.
- New-record IDs, new-record ordering, dictionary ordering, and plot-path ordering are ignored; unrelated fields and all seed records remain significant.
- Leading/trailing whitespace in names, subjects, and bodies is ignored, as are numeric-versus-string durations and equivalent timestamp wrappers.
- Literal `\n` and actual newlines are treated equivalently in email bodies; subject/body case and event/task-name case otherwise remain significant.
- User-requested email bodies must match exactly after outer-whitespace normalisation; reply subjects may be the original subject or `Re: ` plus that subject.
- Forwards may use the native `FW: ` form or a manual `Fwd: `/`FW: ` email containing the complete original body, with a preamble allowed.
- `email/068` requires the exact native forward body because the supplied reference explicitly rejects an augmented-body alternative for that episode.
- “Last N days” is an inclusive calendar-date window beginning N days before 2023-11-30; meetings counted as already met must also start before the stated midnight current time.
- “Last week” means the preceding Monday–Sunday calendar week, 2023-11-20 through 2023-11-26.
- “Next” meetings are the earliest matching events at or after the current time; first/last events on a named day are ordered by start time then ID.
- “Before 12” and “after 3” filter event start times strictly, not event overlap or end time.
- “All future” includes matching events at or after the current time and excludes earlier events.
- The first free slot starts at 09:00 on 2023-12-01, respects all overlapping events, fits the requested duration before 18:00, and may begin exactly when another event ends.
- Explicitly requested meeting times may overlap existing events; the simulator does not invent an additional conflict constraint.
- An unnamed conditional catch-up uses `catch-up`; on the supplied state Sofia was met within three days, Amir was not met within four, and Carlos was not met within seven.
- “Longer than 10 days” compares the latest past meeting date with 2023-11-20; Fatima qualifies for email and Yuki does not.
- An overdue task is any non-`Completed` task with a due date before 2023-11-30.
- “Actively working on” and “in progress” mean exactly `In Progress`, excluding `In Review`, `Backlog`, and `Completed`.
- “Most urgent” means the earliest due date among non-completed tasks, excluding completed tasks even when their dates are earlier; task ID breaks ties.
- The person with the most completed front-end tasks is recomputed from `pre`; email lexicographic order is the deterministic tie-break.
- “Next Friday” is 2023-12-08 relative to Thursday 2023-11-30.
- Proposal inactivity cutoffs are inclusive: six weeks means last contact on/before 2023-10-19 and five weeks means on/before 2023-10-26.
- The analytics conditions are fixed from the supplied reference outcomes: `multi_domain/096`, `/109`, `/120`, `/121`, and `/201` all take their true branch.
- `multi_domain/201` therefore creates only the front-end task and calendar event; it must not send the alternative email or reassign Sofia’s leads.

# Decisions

## Tool simulator

- The empty JSON schemas supply no field constraints, so argument names and required fields are inferred from each tool description and operation.
- Arguments must be strings as documented; unknown arguments, missing required arguments, malformed dates, malformed IDs, invalid enum values, and invalid durations return errors without changing state.
- Calls never propagate exceptions; unknown tools, calls before `reset`, missing records, and unavailable data return `ok=False` with a string error.
- All 60 task IDs map to `state_000.json` as shown by the supplied index, while an adjacent `pre_state_index.json` is honored when present.
- `reset` failures leave an empty, safe environment rather than raising; `state` always returns a deep copy.
- Structured tool results are JSON strings, matching the supplied traces; scalar IDs, paths, and confirmation messages are plain strings.
- New IDs are one greater than the largest currently existing numeric ID in that database, so deleting the greatest ID permits its reuse.
- New records live in the database's `new` list and omit their ID in serialized state, matching the examples; generated IDs remain available internally for subsequent tool calls.
- The simulator clock is fixed at the task-provided `2023-11-30 00:00:00`; new emails use the example's tagged Timestamp representation.
- Searches are case-insensitive; query words are combined with AND, while structured search filters are also combined with AND.
- Email searches inspect subject, body, and sender/recipient, use inclusive calendar-date bounds, sort newest first, and return at most five records.
- Calendar searches inspect event name and participant email, sort by start time, and return at most five records.
- Calendar `time_min` includes events whose end is at or after it and `time_max` includes events whose start is at or before it, so overlapping events are returned.
- CRM searches use inclusive contact/follow-up bounds, sort by last contact date newest first, and return at most five records.
- Project searches sort by due date oldest first and return at most 200 records.
- Name, email, and similar structured filters use case-insensitive substring matching; enum values are normalized to their documented capitalization on writes.
- Directory lookup derives full names from the 20 Atlas addresses and performs case-insensitive substring matching in the supplied directory order.
- ID lookup without a `field` returns the whole record; lookup with a field returns a one-field object.
- Email lookup accepts the documented aliases `sender`, `recipient`, and `sent_date` in addition to stored field names.
- Reply creates an outbox email to the original correspondent with the original subject and the supplied body.
- Forward creates an outbox email with `FW: ` prepended to the original subject and the original body unchanged.
- Event creation/update validates timestamps and positive integer durations but does not invent conflict or working-hour restrictions absent from the tool contract.
- CRM creation fills omitted optional fields with null and validates status, product, and supplied dates.
- Plot creation records but does not write `plots/{start}_{end}_{value}_{type}.png`; duplicate paths are not duplicated in state.
- Optional analytics bounds default to the inferred data range `2023-08-01` through `2023-11-29`; plot defaults are total visits and a line plot.
- The pre-state contains only analytics row counts and a hash, not visitor rows, so only the ten daily total-visits values exposed in the reference traces can be returned faithfully.
- Analytics calls needing unavailable raw rows return `Analytics data not found.` rather than fabricating values; unknown visitor IDs return `Visitor not found.`.

## Verifier

- Grading is based on the requested final workplace state, with trace checks for evidence and destructive/extraneous actions; final answer text is not required by any `pass_means`.
- Every required state change must have at least one successful mutating call of an appropriate tool, while conditional no-op tasks need no mutation.
- Unrequested final changes fail even if the requested changes are also present.
- Successful unrelated creates, sends, deletes, replies, forwards, and plot calls fail even if later calls restore the visible state.
- Updates that were already no-ops in the pre-state are harmless; wrong intermediate updates later corrected by allowed calls are accepted.
- Failed tool calls and read-only calls do not by themselves cause failure.
- Leading/trailing whitespace in user-provided names, titles, subjects, and bodies is ignored, matching accepted examples.
- Email addresses, statuses, lists, boards, products, and inbox/outbox markers are case-insensitive; requested wording otherwise remains case-sensitive.
- Forward prefixes `FW:` and `Fwd:` are case-insensitive, and reply subjects may be unchanged or prefixed with `Re:`.
- A manually sent email can satisfy a reply request when its recipient, subject, and exact stripped body are correct.
- A manually sent email can satisfy a forward request when it has a forward prefix and ends with the complete original body; only a short note or forwarding header may precede it.
- Duplicate or additional outgoing emails fail, and outgoing-email order is irrelevant.
- New event/task/customer IDs and creation order are ignored, but all requested fields and unchanged pre-existing records are checked.
- “First” and “last” on a date mean chronological start-time order with event ID as a deterministic tie-breaker.
- “Next” meetings start at or after the task clock; “future” uses the same inclusive boundary.
- The last N days includes dates from `2023-11-30 - N days` through November 30, and “last week” means Monday November 20 through Sunday November 26.
- “From” a person selects inbox email, and “latest” uses sent datetime with email ID as a deterministic tie-breaker.
- Friday and Tuesday in the calendar requests mean the upcoming December 1 and December 5; before/after times compare event start times.
- “Tomorrow” means December 1; earliest free slots start at 09:00, use 30-minute durations, avoid all overlapping events, and must finish by 18:00.
- Explicitly requested meeting times are honored even when they overlap another event, as in the accepted Friday 15:30 example.
- CRM “leads” means records whose status is Lead, whereas “customers” includes other statuses when explicitly requested.
- Stale proposals must have the requested product and Proposal status and a last-contact date on or before the exact week-based cutoff.
- Project “actively working on” and “in progress” both select only In Progress, not In Review.
- Overdue tasks are non-Completed tasks with due dates before November 30.
- Most urgent means the earliest-due non-Completed task, with task ID breaking ties.
- The person with the most completed front-end tasks is computed from the pre-state; lexicographically greatest email breaks a count tie.
- Conditional calendar, email, CRM, and project branches are recomputed from the supplied pre-state.
- Analytics raw values are unavailable, so the five analytics-conditioned task branches use the outcomes established by their supplied reference episodes.
- Malformed inputs, unknown tasks, and any internal comparison error safely produce `FAIL`.

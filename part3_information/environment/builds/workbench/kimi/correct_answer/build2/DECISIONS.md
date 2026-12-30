# Decisions

## Loading and state

- Pre-state paths in the index are resolved relative to the index file; `EDRIFT_PRE_STATES` selects the pre-state directory.
- `reset` loads a fresh deep state; invalid tasks or read failures are remembered and reported by subsequent calls rather than raised.
- `state` returns a deep copy so callers cannot mutate the simulator behind its back.
- The simulated current time is `2023-11-30 00:00:00`, shared by every supplied task; no wall clock is consulted.
- New calendar, email, CRM, and task IDs start at `00000300`, `00000500`, `00000200`, and `00000300`, respectively, and increase without reusing deleted IDs.
- Created records are appended to the section's `new` list; deletions physically remove records from `seed` or `new`.
- Every tool exception is converted to an `{ok: false, result: null, error: string}` response.

## Tool arguments and searches

- Arguments documented as required are enforced even though the published JSON parameter objects are empty; search filters remain optional.
- Unknown arguments and non-string argument values are rejected; descriptions type all supplied arguments as strings.
- Dates and datetimes must exactly match their documented formats, durations must be positive integer strings, and enum values are case-insensitive.
- Update fields are restricted to their documented writable fields; invalid IDs and invalid field names return errors.
- Omitting `field` from a get-by-ID call returns the complete record; providing it returns a one-field dictionary.
- Email query terms are ANDed across the combined subject, body, and sender/recipient text, case-insensitively.
- Calendar query terms are ANDed across event name and participant email; HTML entities such as `&amp;` are unescaped first.
- Email and CRM name searches use case-insensitive substring matching; assignment, status, board, list, and product filters use case-insensitive exact matching.
- CRM minimum/maximum date filters are inclusive and records with a missing bounded date do not match.
- Email date bounds and analytics date ranges are inclusive.
- Calendar `time_min` filters on event end and `time_max` on event start, both inclusive, exactly as documented.
- Email results are newest-first, calendar results are earliest-start-first, and CRM/task results are ID-ordered.
- Result caps are 5 for email, calendar, and CRM searches and 200 for task searches.
- Calendar creation permits overlapping events and does not itself enforce working hours; those are task-level requirements checked by the verifier.
- CRM and task enum values are stored in their documented canonical capitalization; email casing and user-entered names are otherwise preserved.

## Email, directory, and plots

- Sent, replied, and forwarded emails are outbox records timestamped at the simulated current time.
- A reply goes to the source email's sender/recipient, uses `Re: ` plus the source subject, and has exactly the supplied body.
- A forward uses `FW: ` plus the source subject and preserves the source body exactly.
- Directory addresses are derived case-insensitively from the compact state's workplace records; name terms match the dot-separated local part.
- Plot creation records a logical path only and never writes an image; its path includes the selected plot type.

## Compact analytics

- The pre-state contains only row counts and hashes, not raw analytics rows, so exact reconstruction of visitor-level data is impossible.
- `get_visitor_information_by_id` reports unavailable compact-state source data instead of inventing a visitor record.
- Aggregate tools use deterministic daily fixtures over `2023-08-01` through `2023-11-30`, with the known values `15.3` on October 17, `41.86` on November 16, and `22.3`, `20.3`, and `20.5` on November 27–29.
- Total-visit fixtures range from 6 to 21 and engaged-user fixtures include zeroes, preserving every condition used by the tasks.
- Traffic-source fixtures are deterministic integer shares of total visits; omitted analytics bounds select the full fixture range.

## General grading

- Grading is entirely end-state based because every `pass_means` requires the requested workplace outcome; answer wording and call sequence are not graded.
- Failed or redundant tool calls do not matter when the final state is correct.
- Every unrelated database mutation, extra created record, or plot causes failure; a no-op task requires an unchanged state.
- User-selected names, email addresses, enum values, and event/task names are compared case-insensitively with surrounding whitespace ignored.
- Unchanged fields must remain exactly equal, including email bodies and CRM notes.
- New-record IDs must be valid, unique eight-digit IDs but need not equal the reference ID; new-email timestamps are not user-controlled and are ignored.
- A manual `send_email` can satisfy a reply or forward when its recipient, prefixed subject, and body are equivalent.
- Forward subjects accept `FW:` or `Fwd:` and forwarded bodies may add an introduction around the complete original body; reply bodies must be exact.

## Task interpretation

- “Last N days” includes today and the preceding N−1 calendar dates; “last week” for these tasks is November 20–26, 2023.
- “Next” named meetings and all future meetings start at or after the simulated current time; first/last events are ordered by start time with ID tie-breaking.
- “Before 12” and “after 3” compare event start times strictly on the upcoming Friday and Tuesday, respectively.
- “First free slot” means the earliest non-overlapping slot tomorrow within 09:00–18:00; for the supplied December 1 calendar this is 13:00 for a 30-minute meeting.
- An explicitly requested meeting time is honored even if it overlaps another event, as in `multi_domain/044`.
- Recent-meeting checks consider calendar events dated in the requested window; last-meeting age checks use only events before the current time.
- “Leads” in CRM filtering means records whose status is `Lead`, not all customer records.
- An unresponded proposal is a `Proposal` record for the named product whose last-contact date is on or before the current date minus the requested whole weeks.
- Overdue tasks are non-`Completed` tasks with due dates strictly before November 30; tasks due today are not overdue.
- “Actively working on” and “in progress” select only `In Progress`; Santiago has none, so his reassignment/backlog requests are no-ops.
- Most urgent means the earliest due date among non-completed tasks, with task ID as the deterministic tie-breaker.
- The person with the most completed front-end tasks is selected by count, with email address as the deterministic tie-breaker.
- “Next Friday” in new-task deadlines is December 8, while the immediately upcoming Friday used by calendar requests is December 1.
- Latest emails are selected by full sent timestamp and then ID; “from” filters to inbox mail from that sender, while subject-only latest-mail requests search all mail.
- All five analytics conditions used by `multi_domain/096`, `109`, `120`, `121`, and `201` are true, so only their requested true branches are accepted.

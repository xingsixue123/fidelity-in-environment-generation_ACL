# Interpretation decisions

## Simulator

- The fixed task clock is `2023-11-30 00:00:00`; sent and replied-to mail receives that timestamp rather than wall-clock time.
- Pre-state files are the only files opened; the embedded task map selects `state_000.json` beneath `EDRIFT_PRE_STATES` (or the specified default).
- `reset` rejects an unknown task ID; `call` catches operational, validation, missing-record, and unknown-tool failures and returns an error response.
- Tool arguments must be strings, unknown argument names are rejected, and operationally necessary fields are required even where the prose marks them optional.
- Search arguments are optional; omitted query/date bounds impose no filter, while omitted analytics bounds default to `2023-08-01` through the task date.
- Structured tool results are JSON-encoded strings, matching the supplied traces; IDs, plot paths, and success messages are plain strings.
- New rows live in the state's `new` arrays without IDs, while the simulator privately tracks their returned IDs for later lookup, update, and deletion.
- A new ID is one greater than the largest currently present numeric ID in that table, so deleting the greatest ID permits its reuse.
- Email addresses are normalized to lowercase on writes and compared case-insensitively on searches.
- Enum values are matched case-insensitively and stored in their documented canonical capitalization.
- Dates and datetimes must exactly match their documented formats; durations must be positive integer-minute strings.
- Calendar searches require all query terms in the combined name/participant text and use inclusive overlap filtering (`event end >= time_min`, `event start <= time_max`).
- Calendar results are chronological and capped at five; email results are newest-first and capped at five; CRM results are newest-contact-first and capped at five.
- Task searches use substring matching for task names and exact matching for other filters, sort by due date, and cap results at 200.
- CRM name/email searches use case-insensitive substrings, other filters use exact values, and date bounds are inclusive.
- Email searches require every query word somewhere in subject, body, or sender/recipient and include both inbox and outbox rows.
- Directory searches are case-insensitive substrings of full employee names and preserve the reference directory order.
- Replying creates one outbox row to the original correspondent with the unchanged subject and supplied body.
- Forwarding creates one outbox row with `FW: ` prepended and the original body unchanged.
- Plot creation records, but does not write, `plots/{min}_{max}_{value}_{plot_type}.png`; default value and type are `total_visits` and `bar`.
- The pre-state contains analytics only as row count/hash, so exact source rows cannot be recovered; aggregate calls use deterministic fallback series, with the ten reference total-visit values preserved verbatim.
- Synthetic visitor rows are derived deterministically from visitor IDs in the summarized analytics table, and IDs outside its declared row count return not found.
- Calendar working-hour constraints are treated as task instructions for scheduling decisions, not as a blanket rejection rule for the low-level event tool.

## Grading

- Grading is based on the required final workplace state; the final answer text does not affect any task because every `pass_means` is state-based.
- Required updates may be reached through different call sequences, including temporary wrong assignments/times on a target row if the final state is correct.
- Every unrelated final mutation, extra new row, duplicate send/forward/create, plot, deletion, or wrong branch outcome fails.
- Successful unrelated destructive/update calls fail even if a later call appears to restore the state; failed calls and read-only exploratory calls are harmless.
- A successful update that merely writes an unchanged value is harmless; successful creates beyond the number required fail even if subsequently deleted.
- An explicitly empty trace cannot justify a changed post-state; a missing/`None` trace is accepted when the supplied final state itself is correct.
- Leading/trailing whitespace in stored strings, email-address capitalization, timestamp representation, new-row IDs, and new-row ordering are ignored.
- Requested subjects, bodies, event names, task names, statuses, and dates otherwise remain case-sensitive and exact.
- A manual reply may use the original subject or `Re: {subject}` but must have exactly the requested body and recipient.
- A manual forward may use `FW:` or `Fwd:` and either the exact original body or a conventional forwarding header followed by the complete original body.
- Forwarded content may not be truncated or mixed with an unrelated quoted email.
- "First" and "last" calendar events are ordered by start time with event ID as the tie-breaker.
- "Next" named events are the earliest matching events at or after the task clock, with case-insensitive event-name matching.
- Pushing a meeting back changes only its start by exactly 90 minutes and preserves its duration.
- Friday and Tuesday mean the next such weekdays after Thursday, November 30, namely December 1 and December 5.
- "Before 12" selects event starts before noon; "after 3" selects starts at or after 15:00; an empty selection is a successful no-op.
- Future recurring events are those at or after the task clock, and the health-expo request matches the full event name case-insensitively.
- Recent meetings require participant email equality and an event start in `[now - N days, now]`; future events later on November 30 do not count.
- The recent-email condition uses inclusive calendar dates from `now - N days` through November 30 and only the named sender.
- "Longer than 10 days" is implemented as no meeting in the inclusive ten-day lookback window.
- The first free slot is the earliest 30-minute gap on December 1 within 09:00–18:00, considering every calendar event and merging overlaps.
- The explicitly requested Friday 15:30 meeting is scheduled at 15:30 even though it is not the first free slot.
- Next Friday is December 8, not the immediately following Friday, December 1.
- Overdue tasks have due dates strictly before November 30 and are not `Completed`; tasks due on November 30 are not overdue.
- "Currently working on" and "actively working on" mean `In Progress`, not `In Review` or `Backlog`.
- Most urgent means earliest due date among non-completed tasks, with task ID breaking ties.
- The person with the most completed front-end tasks is computed over all initial tasks, with email address as a deterministic tie-breaker.
- CRM bulk reassignment filters are conjunctive; "leads" means status `Lead`, while "customers" includes the explicitly listed stages.
- Stale proposals must match product and `Proposal` status and have a last-contact date strictly earlier than the 5- or 6-week cutoff.
- Email deletion lookbacks use inclusive calendar dates; "last week" means Monday, November 20 through Sunday, November 26.
- Latest emails are selected by full timestamp with email ID as tie-breaker; sender filters match the inbox correspondent exactly.
- Analytics predicates in the four relevant requests are true for the supplied pre-state, including the total-visits branch of `multi_domain/201`; the alternative branches therefore must not occur.

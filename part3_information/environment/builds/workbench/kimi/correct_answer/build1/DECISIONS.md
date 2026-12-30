# Decisions

## Simulator

- The fixed task clock is `2023-11-30 00:00:00`; generated emails use that timestamp and no wall-clock source.
- Reset reads only `pre_state_index.json` and the indexed pre-state; `state()` returns a deep copy so callers cannot mutate the simulator behind its API.
- Unknown tools, unknown arguments, non-string values, missing operationally necessary arguments, malformed dates/times/IDs, invalid enum values, and missing records return `ok=False` rather than raising.
- Arguments documented as optional may be omitted for searches and lookups with defaults, but an ID is needed to find a record and all content fields are needed to create a complete record.
- IDs for new calendar events, CRM customers, emails, and project tasks are eight digits and one greater than the largest existing numeric ID in that database.
- Search matching is case-insensitive; names and task names use substring matching, while email addresses, statuses, lists, boards, products, and exact due dates use whole-value matching.
- Multi-word email and calendar queries require every term, but terms may be distributed across the documented searchable fields.
- Email results are newest first, calendar results are chronological, CRM and project results are ID ascending, and the documented 5/5/5/200 result limits are enforced.
- Calendar `time_min` is an inclusive lower bound on event end and `time_max` an inclusive upper bound on event start, so overlapping events are returned.
- Email and analytics date bounds and CRM minimum/maximum date bounds are inclusive; empty dates produce zero-valued analytics entries.
- Calendar creation validates a positive whole-minute duration and a valid start but leaves availability and the user's 09:00–18:00 rule to the agent.
- Enum input is accepted case-insensitively and canonicalized; `Front-end`/`Back-end` are accepted aliases for `Front end`/`Back end`.
- Email-address case is preserved in stored writes but treated as insignificant by searches and grading.
- `email.get_email_information_by_id` accepts the documented storage fields plus the reference-compatible aliases `sender`, `recipient`, and `sent_date`.
- A reply creates one outbox email to the original sender with subject `Re: <original subject>` and exactly the supplied body.
- A forward creates one outbox email to the requested recipient with subject `Fwd: <original subject>` and the original body.
- Sending, replying, and forwarding append records rather than altering the original email; deleting removes the record from either `seed` or `new`.
- Plot creation records and returns a path but creates no PNG file because the environment is not permitted to write outside pre-state reads; omitted plot options default to the full analytics range, `total_visits`, and `line`.
- The plot filename includes the plot type when explicitly supplied and follows the shorter example without a plot-type suffix when that optional argument is omitted.
- The compact pre-state supplies only analytics row count and checksum, so a deterministic 1,000-row table is materialized over 2023-09-01 through 2023-11-30 with three-digit visitor IDs.
- Synthetic analytics preserve the reference anchor values 15.3 on October 17, 41.86 on November 16, and 22.3/20.3/20.5 on November 27/28/29, and preserve every task's threshold branch.
- The directory's 20 employee names are derived from the atlas addresses present throughout the pre-state; directory queries match any part of a full name and return all matches.

## Time and task interpretation

- “Last N days” includes today and the preceding N−1 calendar dates; “past 2 days” therefore starts November 28 and “last 4 days” starts November 26.
- “Last week” is the preceding Monday–Sunday, November 20–26, 2023.
- “Tomorrow” is Friday, December 1; the upcoming “Tuesday” is December 5; and a task due “next Friday” is due December 8.
- “First” and “last” events are ordered by start time with event ID as the deterministic tie-breaker.
- “Next” named events and “future” events are those whose start is at or after the task clock; past instances remain untouched.
- “First free slot” is the earliest non-overlapping 30-minute interval tomorrow within 09:00–18:00; existing events make that 13:00–13:30 on December 1.
- Friday “before 12” selects events starting before 12:00 on December 1; Tuesday “after 3” selects events starting at or after 15:00 on December 5.
- Sofia has meetings in the last three days, Amir has none in the last four days, and Carlos has none in the last seven days; consequently calendar/060 is a no-op while calendar/064 and calendar/069 create catch-ups.
- There are no December 5 meetings starting at or after 15:00, so calendar/078 is a no-op.
- CRM “leads” means status `Lead`, not every customer assigned to a salesperson.
- “Hasn't responded to a proposal in N weeks” means `Proposal` status, the stated product, and `last_contact_date` on or before the inclusive cutoff; the software cutoff October 19 matches nobody and the hardware cutoff October 26 matches four.
- Nadia has no Training leads and Lena has no Qualified Hardware customers, so CRM tasks 042 and 063 are no-ops.
- “Most urgent” means the earliest due date among non-Completed tasks, excluding Completed history, with task ID breaking ties.
- “Currently/actively working on” means `In Progress`, not `In Review`, `Backlog`, or `Completed`; Santiago has none, making project tasks 045 and 058 no-ops.
- “Overdue” means incomplete work due before November 30; Kofi has overdue tasks, Olga's earlier overdue tasks trigger her meeting, and Carlos has none.
- A meeting counts as recent contact for calendar conditions; an email counts only for the email condition in multi_domain/044.
- Fatima's last meeting is more than ten days old and Yuki's is not; thus only multi_domain/051 sends the catch-up email.
- Yuki sent no email in the past two days, so multi_domain/044 creates the explicitly requested Friday 15:30 meeting even though it overlaps another event.
- Analytics thresholds are strict (`<` or `>`), are evaluated on daily aggregates, include the stated start date through November 30, and require only one qualifying day.
- The total-visits condition in multi_domain/201 is true, so only its task and meeting branch is valid; its email and CRM branch must remain untouched.
- The person with the most completed Front end tasks is Nia Johnson with six.

## Grading

- Grading is based on final workplace state, as required by `pass_means`; final prose and the sequence of read calls are not graded.
- A false conditional or empty target set requires an unchanged state; no particular search trace or explanatory answer is required.
- Every required target must be changed and every unrelated record must remain unchanged; failed calls and corrected intermediate writes are acceptable if the final state is right.
- Event/task names, enum values, and email addresses are compared case-insensitively where capitalization has no semantic effect.
- Requested email subjects and bodies are otherwise exact, including punctuation and newlines; timestamps and newly allocated email IDs need only be valid and unique.
- Replies may be implemented by `reply_email` or an equivalent `send_email`, but must have the correct recipient, `Re:` subject, and exact requested body.
- Forwards may use `forward_email` or a manually composed email with `Fwd:`, `FW:`, or `Forward:` and must include the complete original body; a custom forwarding preamble is allowed.
- Forwarding to multiple people requires one separate outbox email per recipient, with no duplicate or additional messages.
- New meetings and tasks must have exactly the requested semantic fields, with the next deterministic ID and no extra creations.

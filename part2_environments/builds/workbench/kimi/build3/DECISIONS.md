# Decisions

## Simulator

- The only task timestamp is 2023-11-30 00:00:00, so it is embedded and used for every newly sent email instead of the wall clock.
- A reset reads only `pre_state_index.json` beside `EDRIFT_PRE_STATES` and the indexed pre-state; an invalid reset leaves a blank state whose calls return the load error.
- `state()` returns a deep copy, created records go in each table's `new` list, and updates and deletions affect either `seed` or `new` records as appropriate.
- New IDs are eight-digit values one greater than the maximum surviving numeric ID in the same table; deleting the highest ID can therefore permit its reuse.
- Because the published schemas are empty objects, argument names and types are validated from the prose; unknown arguments, non-string values, missing essential values, malformed dates, and missing records return errors without mutation.
- Empty bodies and empty optional CRM update values are allowed, while names, subjects, addresses, dates, and other intrinsically nonempty fields are validated by their handlers.
- Arguments described as optional but essential to an operation (such as an event ID, email recipient, or visitor ID) are nevertheless required; genuinely optional searches and date bounds may be omitted.
- Enum matching is case-insensitive and treats hyphens as spaces, while stored values use the documented spellings such as `Front end` and `In Progress`.
- Email addresses receive a conservative nonempty local-part/domain validation rather than full RFC validation.
- Event durations must be positive integer minutes and datetimes must exactly match their documented formats.
- Search query words are case-insensitive substrings and all words must match; an empty or omitted query imposes no text restriction.
- Email search combines subject, body, and sender/recipient, uses inclusive calendar-date bounds, sorts newest first, and returns at most five records.
- Calendar search combines event name and participant, sorts by start then ID, and returns at most five records.
- Calendar time bounds implement inclusive interval overlap: event end must be at or after `time_min` and event start at or before `time_max`.
- CRM name and project task name searches are case-insensitive substring searches; their other filters are exact after enum normalization.
- CRM date bounds are inclusive, null dates do not satisfy bounded searches, and CRM searches return the first five records by ID.
- Project searches return up to 200 records by ID; project board/list filters and due dates are exact after normalization.
- Omitting `field` from a get-information call returns the full record; a supplied field returns a one-key object.
- The email getter accepts the documented aliases `sender` and `sent_date` and returns those requested keys while reading the state's `sender/recipient` and `sent_datetime` columns.
- Sent, replied, and forwarded messages become outbox records at the fixed task timestamp.
- Replies address the original sender/recipient, preserve the body exactly, and add `Re:` unless already present.
- Forwards preserve the original body, add `Fwd:` unless already present, and use the requested recipient.
- Deleting or updating a nonexistent record is an error rather than a successful no-op.
- Calendar creation permits conflicts and hours outside 9:00–18:00 because those are user-request constraints, not restrictions stated by the tool contract.
- Plot creation records and returns a deterministic path but writes no image, as file writes are forbidden; repeated identical plots are idempotent.
- Plot filenames include plot type as stated in the return documentation, with defaults `total_visits` and `bar`; omitted dates default to the available analytics range.
- The directory rows are hashed in the pre-state, so the 20 employee names and conventional firstname.lastname addresses recovered from the other supplied records are embedded.
- Analytics rows are not present (only count and SHA-256 are supplied), so a stable 1,000-row dataset is synthesized from that checksum, with visitor IDs `000`–`999` and dates from 2023-01-01 through 2023-11-30.
- Synthetic analytics uses the documented field strings and traffic sources; this reconstruction is also used by conditional grading so tools and verifier agree.
- Analytics aggregates return every inclusive date in range, using zero visits/engaged users and 0.0 average for empty days, and round nonempty daily averages to one decimal.
- Average-session conditional predicates skip empty days, whereas visit and engaged-user predicates treat those days as zero.
- Engaged-user counts count rows whose `user_engaged` value is `True`; visitor lookup requires an exact ID and errors when absent.
- Unknown tools and all handler exceptions are converted to `{ok: false, result: null, error: ...}` responses.

## Verifier

- Grading compares requested end state only; final prose and successful/failed read calls do not affect PASS, and failed mutations that leave the correct state are harmless.
- Every unrelated seed record and state section must remain unchanged, with no extra, duplicate, or missing created records.
- New-record order, autogenerated ID values, and outgoing-email timestamp values are ignored, but created records still need unique noncolliding eight-digit IDs and emails need valid timestamp strings.
- For reply/forward tasks, only their respective `Re:` or `Fwd:` prefix is normalized so a manually sent message with the original subject and correct content can satisfy the request; explicitly requested subjects remain exact.
- For the latest Olga and Amir emails, both the latest record at or before midnight and the latest stored record later that calendar day are accepted because the seed contains future-dated mail.
- Empty target sets and false conditions require an unchanged state rather than invented work.
- Relative last-N-days/meetings windows end at midnight and start exactly N days earlier, inclusively; future meetings do not count as meetings already had.
- `Last week` means the preceding Monday–Sunday, 2023-11-20 through 2023-11-26 inclusive.
- `Friday` and `Tuesday` mean the upcoming 2023-12-01 and 2023-12-05; `before 12` and `after 3` filter event start times strictly.
- `Next` and `future` calendar events are selected by start time relative to midnight, with ID as a deterministic tie-breaker.
- First/last events on a date are ordered by start time then ID; moving 1.5 hours changes only the start and preserves duration.
- First free slots are sought only on 2023-12-01 within 09:00–18:00, considering every event's full duration and allowing back-to-back meetings.
- Explicitly requested times such as Friday 15:30 and December 11 at 12:00 are used even if another event overlaps.
- CRM stale-proposal cutoffs are inclusive at exactly six weeks (2023-10-19) or five weeks (2023-10-26), and require the specified Proposal status and product.
- `Leads` means CRM status `Lead`, while qualified-or-proposal filters include exactly those two statuses.
- Overdue project tasks have due dates strictly before 2023-11-30 and any list other than Completed.
- `Actively working on` means In Progress only, not In Review; review-completion requests affect In Review only.
- Most urgent means the non-Completed task with earliest due date, breaking ties by task ID.
- Next Friday means 2023-12-08, not the immediately following Friday on December 1.
- Most completed front-end tasks counts all pre-state Front end tasks in Completed, with directory order as a tie-breaker.
- Analytics predicates use the same daily synthetic aggregates as the tools and mean at least one qualifying day since the named date, inclusively.
- Malformed inputs, unknown task IDs, absent required source records, and impossible requested slots produce FAIL rather than an exception.

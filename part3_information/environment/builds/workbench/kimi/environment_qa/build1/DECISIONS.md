# Decisions

## Tool implementation

- `now` is the fixed naive timestamp `2023-11-30 00:00:00`; it never advances and only email writes use it.
- Non-null, non-string arguments are converted with `str()` before dispatch, IDs are never zero-padded, and JSON null remains `None`.
- Only the 27 fully qualified tool names and their documented argument names are accepted; aliases and unknown arguments return errors without side effects.
- Failed calls return `ok=False`, `result=None`, and an error string; all unexpected dispatch/parsing exceptions are contained by `call()`.
- Unknown tools use the trace example's error form, `unknown tool 'name'`; unspecified argument-error wording is descriptive and deterministic.
- Internal row order is seed order followed by creation order; updates preserve position and hard deletes remove the row immediately.
- The calendar seed frame is chronological by `event_start` as specified by the search contract, notwithstanding the pre-state JSON dictionary's key order; created events remain at the end.
- New IDs are the current table maximum plus one, so deleting the maximum permits its reuse; snapshot classification is by ID, including the reused-seed-ID special case.
- Snapshot `new` rows omit their generated IDs and are sorted by canonical JSON content; plot paths are sorted without deduplication.
- The full analytics and directory tables remain internal, while their original `{rows, sha256}` stubs are returned unchanged by `state()`.
- Datetime parsing uses ISO-compatible `datetime.fromisoformat`, including date-only values, missing seconds, and `T`; impossible and natural-language dates produce `DateParseError` errors.
- A full datetime supplied as an email date bound is compared by its date part, discarding its time part.
- Calendar time filtering parses every query-matching row before applying the five-row limit, computes ends only for `time_min`, and treats both bounds inclusively.
- Equal-timestamp email search results retain table/creation order; otherwise results are newest first, with at most five rows.
- Email search renders `sent_datetime` as a date only when every selected row is at midnight, and otherwise renders full seconds.
- Email bodies and subjects are stored verbatim; only recipient/participant/assignee addresses designated by the owner are lowercased.
- An email recipient is valid when its converted string contains both `@` and `.` anywhere; no directory or domain check is made.
- CRM and PM searches treat empty filters as omitted, combine filters with AND, and retain table order; seed nulls are exposed as `NaN`, while newly stored nulls remain null.
- `traffic_source_count` with no source counts all traffic, and analytics range results omit days outside the fixed table rather than manufacturing zero-visit days.
- Visitor lookup returns a list of all matching full visitor rows (an empty list for no match); visitor values use the string representation shown in the tool example.
- The unspecified analytics rows are a fixed deterministic set of 1,000 unique visitors over all 90 dates from September 1 through November 29, with 12 visits on the first 10 days and 11 thereafter.
- Synthetic session durations cycle deterministically from 5 through 60 seconds with every eighth day elevated, every seventh day has zero engaged users, and the four traffic sources cycle across rows.
- These analytics rows make all five conditional analytics tasks take their primary branch: the two duration comparisons and the November duration comparison succeed, engaged users has zero-days, and total visits exceeds three.
- `create_plot` accepts exactly the seven values and four plot types in `tools.json`, returns the owner-specified `plots/..._{plot_type}.png` path, and never renders a file.
- Empty-string `new_value` is accepted for non-enum update fields because only null is explicitly forbidden; empty required IDs and fields remain missing.
- An entirely emptied table starts generated IDs at `00000000`; this situation is outside all tasks and avoids a maximum-of-empty failure.
- Directory order is sorted address order; no-match directory lookup and empty visitor lookup follow their respective error/list conventions.

## Expected task outcomes

- “First free slot tomorrow” is `2023-12-01 13:00:00` for 30 minutes, using all seeded events, 09:00–18:00 bounds, and half-hour chronology.
- Sofia's November 27 meetings make `calendar/060` a no-change task; later-on-November-30 meetings do not count as past meetings.
- Amir and Carlos have no qualifying recent meetings, so `calendar/064` and `calendar/069` create their 13:00 catch-up events.
- Fatima's November 30 event is future and her earlier meeting is over ten days old, so `multi_domain/051` sends email; Yuki's November 22 meeting makes `multi_domain/056` unchanged.
- “Friday” and “Tuesday” mean the upcoming December 1 and December 5; “before 12” and “after 3” filter event start times strictly.
- “Next” and “first/last” calendar selectors use chronological start time, and “future” means strictly after fixed `now`.
- CRM proposal aging uses `status=Proposal`, the named product, and inclusive `last_contact_date <= now - N weeks`; no software proposal meets six weeks, while four hardware proposals meet five weeks.
- “Most urgent” means the earliest due date among tasks not already `Completed`, with task ID as a deterministic tie-breaker.
- Completed-task counts include all completed Front end tasks; Nia has the unique maximum and receives the analytics-generated task.
- Overdue means unfinished with `due_date < 2023-11-30`; same-day and completed tasks do not qualify.
- Email date selectors include later-on-November-30 rows, the last-four-days window starts November 26 inclusive, and email/049 uses the previous Monday–Sunday calendar week.
- The December 11 meeting lasts 90 minutes at 12:00 and the explicit Friday Yuki meeting is December 1 at 15:30, even where other events overlap.

## Grading

- Each task is graded against an in-memory canonical replay on the supplied `pre`; reads, failed writes, intermediate updates, and the final answer do not affect the verdict.
- All tables, including analytics, directory, and plots, are compared exactly after only the documented normalizations; any unrequested surviving change fails.
- Successful email write calls in the trace must not exceed the required number, which rejects wrong, extra, duplicate, and sent-then-deleted email without making trace presence a positive requirement.
- A calendar/CRM/PM create returning any original seed ID proves delete-and-recreate and fails; duplicate newly created non-email rows deleted before the end are otherwise allowed.
- Quoted send/reply subjects and bodies ignore only leading/trailing whitespace; quoted bodies otherwise compare byte-for-byte, including real versus literal line breaks.
- Unquoted new task names and the calendar/016 event name compare case-insensitively with surrounding whitespace stripped, but internal whitespace and punctuation must match.
- Reply subjects allow repeated case-insensitive `Re:` prefixes; forward subjects allow repeated case-insensitive `FW:`/`Fwd:` prefixes, and copied source subjects otherwise ignore case and outer whitespace.
- A manually composed forward must contain the complete original body verbatim and may add a cover note; a note reproducing or scoring at least 90% similarity to another substantial seeded email body is rejected.
- Email/072 requires exactly one outbox row per recipient; prefix normalization permits forwarding the first outbox copy for the second recipient.
- The analytics/PM deadline accepts both `2023-12-01` and `2023-12-08`, with no other due-date normalization.
- Canonical event starts, durations, due dates, statuses, lists, and boards otherwise require the owner's exact storage spellings.
- No-change tasks pass with unchanged state and an empty trace, regardless of missing lookups or answer text.
- Malformed inputs, unknown task IDs, inconsistent write traces, and verifier-internal failures conservatively return `FAIL`; `verify()` never raises.

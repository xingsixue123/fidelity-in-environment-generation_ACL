# Decisions

## Tool semantics

- Unknown tools use `unknown tool '<name>'`; unknown arguments use `unknown argument '<name>' for tool '<tool>'`, and non-dictionary argument payloads use `arguments must be a dictionary`.
- `state()` sorts each `new` list by canonical JSON (`sort_keys=True`, UTF-8 characters preserved) after removing generated ids; dictionary insertion order is not semantically significant to the verifier.
- Datetime parsing accepts Python ISO date/datetime forms (including date-only, `T`, missing seconds, and fractional seconds) plus the corresponding slash-separated forms; other natural-language dates are rejected.
- A full datetime supplied as an email date bound is compared by its date part, discarding its time of day.
- Emails tied on `sent_datetime` retain table order after the newest-first stable sort.
- Calendar time-filtered searches parse every query match before truncating to five, so malformed matching rows fail even if five earlier valid rows exist.
- Empty strings are accepted as update `new_value`s; only null is treated as an omitted update value.
- CRM seed nulls are returned from searches as Python `float('nan')` (rendered by the standard JSON encoder as `NaN`), while nulls in newly added customers remain null.
- The directory contains the 15 task assignees in first-appearance task-table order followed by the 5 CRM owners in first-appearance CRM order, excluding duplicates.
- Visitor lookup returns a list of all matching rows and returns `[]` when the visitor id has no rows.
- The fixed analytics table has 1,000 deterministic rows distributed round-robin over the 90 dates, visitor ids `00000000` through `00000199`, and the synthetic values implemented in `Env._make_analytics`.
- Analytics visits and engaged users count rows (engagement is a true flag), average duration is the arithmetic mean, and omitted analytics bounds or traffic source apply no filter.
- Analytics traffic-source matching is exact and case-sensitive; an empty result from any per-day analytics tool is `{}`.
- The synthetic analytics make all five conditional analytics tasks take their primary branch: each requested threshold comparison occurs on at least one included day.
- Plot value and type choices are exactly those listed in `tools.json`; validation messages join those choices with commas in documented order.
- An empty table cannot allocate a new id; this unreachable seeded-state edge is reported as a normal failed call rather than allowed to escape `call()`.

## Grading

- Expectations are recomputed from `pre`; an unknown task id, malformed post-state, or malformed trace fails closed without raising.
- All non-email state is compared exactly after only the documented allowances, so extra keys, rows, cells, plots, or read-only-table changes fail.
- Successful send/reply/forward calls in the trace must equal the required final outbox-row count, which rejects sent-then-deleted and duplicate-then-deleted email.
- A successful trace delete of a seed record that the expected state retains fails even if a look-alike was recreated; temporary duplicates of newly created non-email records may be deleted without penalty.
- Unquoted copied/composed names are normalized with `strip().casefold()` only for the calendar/016 event rename and the two unquoted project task names; quoted names remain exact.
- “First free slot from tomorrow” means the earliest 30-minute gap on 2023-12-01 within 09:00–18:00 across the whole calendar, namely 13:00:00; overlaps elsewhere are not permitted when choosing this slot.
- “Next” named meetings are the earliest matching events starting strictly after 2023-11-30 00:00:00.
- “Friday before 12” and “Tuesday after 3” mean the upcoming 2023-12-01 and 2023-12-05, respectively, with strict comparisons on event start; the Tuesday task therefore requires no deletion.
- “Future” Health & Wellness Expo events are those starting strictly after the frozen current time.
- “Haven’t responded … in N weeks” means status `Proposal`, matching product, and `last_contact_date` strictly earlier than the date N weeks before 2023-11-30.
- “Most urgent” means the earliest due date among tasks not in `Completed`, breaking any tie by task id; completed tasks are never reassigned under this rule.
- Overdue means not `Completed` with `due_date` strictly before 2023-11-30; tasks due on the current date do not qualify.
- Latest-email choices use the greatest timestamp over all seed emails, with subject/sender filters from the request and no cutoff at midnight.
- Reply subjects accept zero or more case-insensitive `Re:` prefixes; forward subjects accept zero or more case-insensitive `FW:`/`Fwd:` prefixes, while the remaining copied subject is compared case-insensitively with surrounding whitespace ignored.
- A composed forward must contain the source body verbatim; its remaining cover note fails if it contains another seed body or has at least 85% normalized sequence similarity to one at comparable length.
- Dictated send/reply bodies and subjects ignore leading/trailing whitespace only; composed forwards are the sole emails allowed an added cover note.
- The accepted alternative next-Friday due dates are normalized only for multi_domain/120, multi_domain/121, and multi_domain/201.
- multi_domain/096, /109, /120, /121, and /201 are graded as true conditions regardless of reads in the trace; their required email/event/task actions therefore must be present.
- No task requests a plot, so every plot-table difference from `pre` fails.
- The final answer text is ignored completely, including for question-style and no-op tasks.

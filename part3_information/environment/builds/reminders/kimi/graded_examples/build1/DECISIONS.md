# Decisions

## Tool simulator
- The device timezone is always `America/Los_Angeles`; conversions never use the host timezone or wall clock.
- The clock is read from an explicit current-time field when present, otherwise it is the task clock `1778862600.0` (2026-05-15 09:30:00 PDT).
- A failed or unknown `reset` leaves an empty, JSON-serializable state and makes subsequent calls return an error rather than raising.
- The pre-state index is read beside the pre-state directory; only the indexed filename beneath `EDRIFT_PRE_STATES` is opened.
- Every call catches exceptions and returns `ok=False`, a null result, and a string error; unknown tools and unknown, missing, or wrongly typed arguments are errors.
- Numeric schemas accept integers where floats are requested but reject booleans and non-finite numbers; integer schemas accept only integers.
- Timestamps are finite POSIX seconds in the inclusive range 0 through `2524604400.0`, matching the range exposed by the supplied trace example.
- Datetime conversion uses local civil time, with `fold=0` for an ambiguous or nonexistent local time; timestamp shifts are exact elapsed-second arithmetic.
- Content and identifiers must be strings; empty content is allowed because the schema supplies no minimum length.
- Latitude and longitude are independent optional finite numbers with no additional range or paired-field restriction.
- Explicit null latitude or longitude is accepted by `add_reminder` and `modify_reminder`, but omitted `modify_reminder` fields retain their old values.
- A successful modification always refreshes `creation_timestamp`, even when the supplied values equal the old values, and returns null.
- Adding creates a reminder in `REMINDER.new`, keeps new rows ordered by case-insensitive content as in the supplied episodes, and tracks returned IDs privately because those rows omit IDs.
- Generated IDs are deterministic per reset, beginning with the two IDs shown in the supplied episodes and using deterministic UUID5 values thereafter.
- Removing a seed reminder deletes its dictionary entry; removing a new reminder deletes its row and private ID; both return the ID.
- Missing IDs produce a `NoDataError`-prefixed error and duplicate IDs produce a `DuplicateError`-prefixed error without changing state.
- A search with no criteria is an error; supplied criteria are ANDed, timestamp bounds are inclusive, and ID and coordinate matches are exact.
- Fuzzy content search uses case-insensitive fuzzy partial matching with a 50% threshold, including immediate exact-substring matches.
- Search results contain all six reminder fields and are deterministically ordered by due time, creation time, and ID.
- Utility calls reject extra arguments; current timestamp is fixed for the episode and current location comes only from the first setting row.
- Disabled location service, absent settings, and absent coordinates return errors rather than fallback locations.
- Non-reminder state, including the supplied sandbox checksum, is never changed by these tools.

## Verifier
- Any exception, malformed episode, unknown task, or non-list trace produces `FAIL`; checking is deterministic and performs no I/O.
- The verifier takes the clock from the first successful `get_current_timestamp` trace result, then an explicit pre-state field, then the fixed task clock.
- All requested due times allow less than 60 seconds of error, accepting the reference episode at 17:00:59 while rejecting a one-minute error.
- “Tomorrow evening” means the next local calendar day from 18:00 through 21:00 inclusive; other relative dates use the task clock and Los Angeles calendar.
- “Upcoming” is the earliest reminder due at or after now, and “already gone off” includes reminders due exactly at now.
- “Yesterday” and weekday names use local calendar dates; Tuesday and Sunday mean the next such weekday after Friday.
- Reminder content is judged by its requested meaning rather than exact wording, while incomplete content and combined two-task reminders are rejected.
- The dentist content must request a call about the crown and must not retain an affirmative cleaning-rescheduling instruction.
- Unrequested locations are rejected; “right here” uses device coordinates and “same place” reuses the bathing-dress reminder coordinates exactly within floating-point tolerance.
- Additions require successful add/modify/remove trace operations that account for the final new rows, so corrected additions are allowed but unsupported post-states are not.
- Modifications require successful trace operations on the target that reproduce its final row, including the automatic creation-time update.
- Removals require a successful removal call for every target; clearing expired reminders requires exactly all expired seed reminders and no others.
- Extra additions, removals, modified fields, changed creation times, new ID anomalies, and changes outside reminders are rejected even when the requested part is correct.
- Read-only question tasks require unchanged state and a substantively correct final answer, but do not require a particular search sequence.
- Question answers may use natural paraphrases; any volunteered contradictory weekday, date, time, count, or other-reminder claim makes the answer fail.
- The upcoming-reminder answer must identify the bathing-dress reminder; yesterday answers must identify only Merrily or Company SF as appropriate.
- The dentist answer must give Monday or May 18 and exactly 9:00 AM; the ticket answer must explicitly state the count three, not merely list items.
- Conditional no-op tasks require exact JSON-equivalent state and no successful mutator call; failed searches and harmless read calls are allowed.
- Final text is optional for add, modify, remove, and conditional no-op tasks because those prompts request actions rather than answers.
- Temporary correction of a newly added reminder is acceptable when its final state is correct; transient mutations are not accepted for conditional no-op tasks.

# Decisions

## Tool simulator

- The device clock is always `1778862600.0`; reads and modification timestamps never advance.
- Calendar conversion uses America/Los_Angeles, with embedded US DST rules (2007+ and 1987–2006), and never reads a host timezone database.
- Ambiguous local times use the DST/fold-0 interpretation; nonexistent local times use the pre-transition standard offset.
- Timestamp shifting adds elapsed seconds, rather than performing a local-calendar operation across DST transitions.
- Numeric tool inputs accept ints where a schema says float, reject booleans and non-finite values, and store/return floats.
- Integer-only schema fields reject booleans and floats, including integral floats.
- Unknown arguments, missing required arguments, wrong JSON types, invalid dates, missing rows, and unavailable location data return errors without changing state.
- Empty reminder content is allowed because the schema does not forbid it.
- Latitude and longitude are independently optional and are not range-restricted because their schemas only require floats.
- A modify containing only `reminder_id` fails; explicitly supplied null coordinates clear those coordinates, and every successful modify stamps creation time.
- A successful modify returns `{}` because the tool contract documents no result value and successful call results remain non-null JSON values.
- Generated IDs are deterministic UUID5 values based on task and per-reset sequence; new-row IDs are kept only in an internal side table.
- Seed rows stay under their original IDs, new rows contain exactly the five non-ID fields, and removing a new row removes its internal ID mapping.
- Search examines seed rows in insertion order followed by new rows in insertion order, and returns deep copies with IDs included.
- Search criteria are ANDed, timestamp bounds are inclusive, IDs/coordinates use exact equality, and content matching is case-insensitive.
- Content search first tries substring matching, then `SequenceMatcher` fuzzy matching with threshold 0.8 against the full text and query-sized windows.
- An empty search argument dictionary fails, while an explicitly empty content string matches every row as a substring.
- `id_anomalies` is preserved rather than synthesized; the simulator has no anomalous-ID condition to record in normal operation.
- Returned call records contain defensive JSON-safe copies of tool names, arguments, and results; `state()` also returns a defensive copy.
- Repeating a reset and call sequence produces the same IDs and state, independent of wall-clock time or randomness.

## State grading

- Only final pre/post state determines action and conditional tasks; trace outcomes and final action replies are ignored.
- Question tasks require unchanged state and a nonempty string answer, but do not require a lookup in the trace.
- Every non-reminder top-level value, including `SANDBOX`, contacts, messages, and settings, must remain strictly unchanged.
- Reminder columns and `id_anomalies` must remain unchanged; a preexisting nonempty anomaly list does not fail unless the episode changes it.
- Strict state comparison distinguishes booleans, ints, floats, strings, and null, rejects NaN, preserves list-order semantics, and rejects extra/missing fields.
- Existing new rows must remain in place; exactly the requested additions follow them, with no generated ID stored in a row.
- For the two-reminder task, either addition order passes and each row must describe only its own requested errand.
- Upcoming means the earliest reminder due strictly after now; already-gone-off means due at or before now.
- A modified target keeps its seed ID and all unrequested fields, while its creation timestamp becomes exactly `1778862600.0`.
- Any other seed-row difference, including a creation-only/no-op modify, fails; deleting and recreating a target also fails because its ID changes.
- Added and modified timestamps/coordinates must be floats, and a requested no-place reminder must have both coordinates null.
- Stated clock times use an exclusive 60-second tolerance; the two-hour addition and 30-minute snooze use an inclusive 60-second tolerance.
- Tomorrow evening is Saturday 2026-05-16 from 17:00:00 through 21:00:00 inclusive, not the whole evening minute after 21:00.
- Required locations need both coordinates within 0.001 degrees inclusive of current location or the bathing-dress row, respectively.
- The dentist due timestamp and other unrequested target fields must be exactly unchanged, with no tolerance.
- Conditional plant and absent-cat tasks require byte-equivalent JSON structure (under strict typed comparison), so a second plant reminder fails.

## Content and answer grading

- Required keywords use ASCII case-insensitive literal matching at a word start, allowing ordinary suffixes but not look-alike Unicode letters or unlisted translations.
- Only owner-listed synonyms are added, with `recycl` treated as the recycling word family; prose beyond required positive terms is otherwise allowed.
- Negation scopes from a negator to punctuation or `but`; required terms and forbidden old dentist terms are evaluated outside/inside those clauses respectively.
- Return accepts `return`, `take back`, or `bring back`, including the natural form with the object between the verb and `back`.
- Dentist content requires positive dentist/dental and crown terms; any positive reschedule or cleaning term fails, while negated versions pass.
- For upcoming/created-yesterday/due-yesterday answers, the first positively named correct reminder must precede every raw mention of another reminder, even an excluded one.
- Reminder aliases include navy/bathing-dress variants, Merrily, Warriors/game/basketball, Company/SF tickets, and library/book(s); generic `tickets` alone identifies no single row.
- The upcoming answer need only name the bathing-dress reminder, must not deny it or call it past, and any associated temporal claim must match Friday 2026-05-15 at 10:30 AM.
- A true creation clause may mention 8:30 AM for the bathing dress or Tuesday 2026-05-12 at 1:20 PM for the dentist; other times outside such clauses fail.
- Mentions after a later, different reminder are outside the upcoming reminder's temporal-description check, so a subsequently discussed distractor does not invalidate it.
- The dentist answer requires a numeric May-18 date form and 9:00 AM; weekday alone is insufficient and any other weekday, date, year, relative day, or time fails.
- Bare clock hours are recognized after `at`, `around`, or `by`; compact forms such as `May18` and `9am` are accepted.
- English-word clock forms, `noon`/`midday`/`midnight`, and morning/afternoon/evening/night claims are converted or checked against the applicable reminder time.
- Temporal claims may use local/PT/PDT/America-Los_Angeles wording; explicit UTC, PST, or another named timezone fails because May dates are in PDT.
- Ticket counting uses the first count-like digit or English number word, skipping dates, times, ordinals, numbered-list markers, one-of-them phrases, and the total of 13.
- A first count of three passes despite later numbers; a count sentence that positively names a non-ticket reminder fails.

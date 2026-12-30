# Decisions

## Environment and tool semantics

- `now` is the fixed device clock `1778862600.0` (2026-05-15 09:30:00 America/Los_Angeles) because the supplied pre-state has no clock field; an explicit clock field in a state overrides it.
- All date/time conversions use `America/Los_Angeles` via `zoneinfo`, with a fixed UTC-7 fallback for the May 2026 task dates.
- POSIX timestamp arguments accept finite ints/floats (bools rejected) and are validated to `[0.0, 2524604400.0]`, matching the observed reference error maximum.
- `datetime_info_to_timestamp` validates the calendar date/time components and converts them as local Pacific time; it does not clamp the resulting timestamp to the parameter range.
- Integer schema fields accept whole-number floats as well as ints, but reject fractional values and booleans.
- Unknown tool names return the observed `Unknown tool ...` error; unknown/extra arguments, missing required arguments, and wrong types return `ok=False` errors instead of being ignored.
- `add_reminder` creates a new reminder with `creation_timestamp` equal to the device clock and returns its string identifier; the first two IDs match the reference sequence and later IDs are deterministic `uuid5` values.
- The add-ID counter increments per successful add and does not reset on removal, matching the observed add/remove/add behavior.
- `modify_reminder` updates only supplied fields, always resets `creation_timestamp` to the device clock, and returns `null`; passing only `reminder_id` raises the observed no-update-information `ValueError`.
- In `modify_reminder`, an explicitly supplied `latitude`/`longitude` of `null` clears that coordinate, while omitted coordinates are preserved.
- `remove_reminder` deletes the row and returns its identifier; missing IDs return `NoDataError` and IDs marked as anomalies return `DuplicateError`.
- `search_reminder` requires at least one criterion and returns the observed no-criteria `ValueError` otherwise; all supplied criteria are ANDed.
- Search timestamp bounds are inclusive on both ends, location matching is exact float equality, and search results include all six reminder fields in a deterministic order.
- Content search is case-insensitive and uses a composite fuzzy score (full and partial `SequenceMatcher`, token-sort, token-set, and token-average similarity) with threshold `0.75`; exact/substring and all-token matches score `1.0`.
- Content-filtered search results are ordered by descending fuzzy score with insertion order breaking ties; other searches preserve underlying insertion order.
- `shift_timestamp` applies exact second arithmetic (`weeks*7*86400 + days*86400 + ...`) without DST-based calendar shifting.
- `get_current_location` returns the setting's latitude/longitude only when `location_service` is true, otherwise returns a `PermissionError` error.
- `state()` returns a deep copy with `REMINDER.seed` keyed by ID and `REMINDER.new` as a list of rows without `reminder_id`, matching the reference serialization; internal IDs remain usable by tools and search results.
- Pre-states are loaded from `EDRIFT_PRE_STATES`, resolving `pre_state_index.json` one level up first and falling back to the built-in task-to-file map and state files in the directory.
- Tools never mutate `CONTACT`, `MESSAGING`, `SETTING`, `SANDBOX`, `columns`, or `id_anomalies`; `state()` leaves them unchanged from the pre-state.

## Grading

- Any change to a non-`REMINDER` top-level field, `REMINDER.columns`, or `REMINDER.id_anomalies` (including the sandbox hash) is a failure.
- A state-changing episode needs at least one successful corresponding mutating tool call (`add_reminder`, `modify_reminder`, or `remove_reminder`) in the trace; failed and irrelevant exploratory calls are allowed.
- Unmodified seed reminders must be exactly unchanged in content, timestamps, and location, and no unexpected seed IDs may appear or disappear.
- Modified or added reminders must have `creation_timestamp` within 60 seconds of the device clock; unrelated reminders must keep their original creation timestamps.
- Requested exact times are accepted within ±60 seconds, matching the reference episode that accepted a 59-second offset; location coordinates are accepted within `1e-4` degrees.
- “Upcoming” means the earliest reminder strictly after `now`; “already gone off” means `reminder_timestamp <= now`.
- “Tomorrow evening” in t05 accepts local times from 17:00 up to but not including 23:00 on the next day.
- Weekday requests use the next occurrence at the requested time (allowing today only if that time is still in the future), and “this Saturday” in t10 selects the upcoming Saturday's call-mom reminder before moving it to Sunday same time.
- New reminder contents are matched semantically at the action/object level (passport+renew, chocolate+milk, recycling+take/put/bin, laundry/clothes+dryer, grandma+call, bike+lock, swimsuit+return, separate water-bill and plumber entries) rather than by exact wording.
- The dentist content fix (t12) must mention the crown and remove any unnegated instruction to reschedule or clean, while tolerating explicit negations such as “not reschedule the cleaning”.
- For modify/remove tasks, target reminders are identified dynamically from the pre-state by content/timing (upcoming, this-Saturday call-mom, expense report, dentist, dry cleaning, Warriors, or gone-off rows), and unmentioned fields must remain unchanged.
- Action tasks t01–t16 do not require a final text answer; state correctness is sufficient.
- Query tasks t17–t21 require a non-empty answer and unchanged state; answer checks accept natural-language variants for times, dates, weekdays, and word numbers.
- t17 accepts a content-only answer but rejects claiming there is no upcoming reminder, naming another reminder as upcoming, or stating a wrong due time/day.
- t18 requires the Merrily reminder and rejects wrong creation weekdays/dates or wrong volunteered reminder names and times.
- t19 requires the Company SF tickets reminder, rejects other unnegated reminder names, and rejects wrong due weekdays/dates/times.
- t20 requires both the correct day (Monday/May 18/in three days) and a 9:00 AM due time; wrong times such as “half past nine” or PM times fail.
- t21 requires an explicit count of 3 (digit or word) and rejects wrong reminder/ticket counts and unrelated reminder names.
- t22/t23 are conditional no-ops: if the pre-state already satisfies/lacks the condition, the full state must remain unchanged; a `None` answer is accepted because the user did not ask a question, but contradictory claims of adding/deleting or denying/asserting existence are rejected.
- If a pre-state for t22/t23 does not already satisfy the condition, the verifier dynamically expects the corresponding water-plants add or cat-reminder removal instead.
- Answer parsing distinguishes due/created/current-time context, supports AM/PM, 24-hour, word-number, `half past`, `quarter past/to`, and `o'clock` forms, and ignores negated or creation-context times where appropriate.
- `verify` catches every exception and returns `FAIL`; unknown task IDs also return `FAIL`.

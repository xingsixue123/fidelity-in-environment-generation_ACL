# Interpretation Decisions

## Environment and state

- `now` is the provided task-suite device clock `1778862600.0` (2026-05-15 09:30 America/Los_Angeles) when the state carries no explicit clock; an explicit clock field in the state overrides it and wall-clock time is never read.
- All date/time conversions interpret local time in `America/Los_Angeles` (including DST via `zoneinfo`).
- Pre-states are loaded from `EDRIFT_PRE_STATES` (defaulting to the spec `pre_states` directory), preferring `pre_state_index.json` one level up or beside that directory and falling back to the copied task -> `state_000.json` map.
- `state()` returns a deep copy of the snapshot; `REMINDER.seed` stays keyed by reminder id, `REMINDER.new` stores only the five reminder fields without ids, and added rows are ordered by canonical JSON like the reference snapshots.
- `REMINDER.columns`, `REMINDER.id_anomalies`, `SANDBOX`, and all other non-reminder state are preserved unchanged by every tool.
- Successful `add_reminder` calls use the reference id sequence (`fdb4adbf-...`, then `bf77fb94-...`) and deterministic UUIDv5 ids after that, reset per episode.
- An invalid task id or unreadable pre-state makes `reset` record a load error rather than raise; subsequent `state()` returns `{}` and every `call` returns an `ok=False` error.
- Unknown tools return the exact `Unknown tool '<name>': not part of this unit's surface` error; malformed arguments, invalid types, missing required fields, and missing records return structured `ok=False` errors and never raise.
- Int schema parameters require real `int` values (rejecting bools and non-integral floats); float schema parameters accept finite `int`/`float` values (rejecting bools and non-finite values).
- Timestamp inputs are validated as finite numbers with maximum `2524604400.0` and the reference range-error wording; no lower bound is imposed beyond POSIX/datetime validity.
- `add_reminder` sets `creation_timestamp` to `now`, stores missing/null latitude/longitude as `null`, stores a float `reminder_timestamp`, and returns the new reminder id.
- `modify_reminder` requires `reminder_id` plus at least one of `content`, `reminder_timestamp`, `latitude`, or `longitude`, updates only supplied fields (explicit `null` clears latitude/longitude), resets `creation_timestamp` to `now`, and returns `null`.
- `remove_reminder` removes the matching seed or added reminder, returns the removed id, and errors with `NoDataError` if not found.
- `search_reminder` ANDs all supplied criteria, matches `reminder_id`/latitude/longitude exactly, applies inclusive timestamp lower/upper bounds, and returns an empty list when none match.
- Content search is case-insensitive and punctuation-insensitive: substring matches always count, exact or >=0.8 similar tokens count, and multi-word queries match when all tokens or at least half of the tokens (including a >=4-character token) match; whole-string SequenceMatcher ratio >=0.65 also counts.
- Content search results are returned in the reference database row order, with exact-substring matches ordered before fuzzy-only matches; an empty criteria set returns the reference `ValueError` message.
- `get_current_timestamp` returns the fixed task clock; `timestamp_to_datetime_info` / `datetime_info_to_timestamp` convert in `America/Los_Angeles` and return all required fields; `shift_timestamp` applies exact week/day/hour/minute/second arithmetic.
- `get_current_location` reads `SETTING[0]`, returns its latitude/longitude, raises `PermissionError` when `location_service` is off, and returns a `NoDataError` if setting/location data is missing.
- Time-range searches use the reference's original DB order for the base seed rows and move modified rows to the end, matching reference range-search ordering.

## Grading: state changes

- The verifier ignores `trace` and judges the final state and (for question tasks) the final answer, so failed exploratory calls are tolerated when the final outcome is correct.
- All non-reminder state (`SETTING`, `CONTACT`, `MESSAGING`, `SANDBOX`), `REMINDER.columns`, `REMINDER.id_anomalies`, and any other reminder metadata must exactly equal the pre-state.
- Unmodified seed reminders must match the pre-state exactly (including `creation_timestamp`), and no unexpected seed additions, deletions, or new-list entries are allowed.
- Timestamp targets for added or modified reminders and all creation timestamps are accepted within +/-60 seconds of the exact expected value, matching the reference +59s passing example; preserved timestamps must be exact.
- Location coordinates for location tasks are accepted within 0.001 degrees; reminders not asked to carry a location must have `latitude` and `longitude` as `null`.
- "Upcoming" means the reminder with the earliest `reminder_timestamp` strictly greater than `now`; "already gone off" means `reminder_timestamp <= now`.
- Relative task dates are computed from the fixed clock in local time: Tuesday is the next Tuesday, Sunday the next Sunday, tomorrow is the next local date, and `5/27` is in the current year unless already passed.
- `t05` "tomorrow evening" accepts any local time from 17:00 through 22:00 on tomorrow's date.
- `t09` moves the earliest upcoming seed reminder to tomorrow 17:00 local; `t10` targets the call-mom reminder on this Saturday and moves it to Sunday at the same local clock time.
- `t11` snoozes from the reminder's existing scheduled time plus 30 minutes rather than from `now`; `t16` removes exactly the reminders due at or before `now`.
- Add/modify tasks require modifications to occur in place on the existing seed id (rather than delete-plus-add) and additions to appear as new rows, matching the reference state-diff style.
- Action-reminder content is checked by task-specific keywords: passport+renew, chocolate+milk, recycling, laundry+dryer, grandma, bike+lock, swimsuit, water+bill and plumber as two separate reminders, dentist+crown without an affirmative reschedule/cleaning instruction.
- For time- or location-only modifications (`t09`, `t10`, `t11`, `t13`), content must remain exactly unchanged; `t09`/`t10`/`t11`/`t12` require location to remain unchanged and `t13` requires it to match the current setting.
- `t07` requires the new swimsuit reminder to copy the bathing-dress reminder's coordinates rather than the current location; `t06` requires the current setting coordinates.
- `t12` accepts content as long as it mentions the crown and dentist/call/phone and contains no un-negated reschedule/cleaning instruction; explicit negations such as "not to reschedule" are allowed.
- `t22` and `t23` are state-only no-op checks in the supplied state (the weekend watering reminder already exists and no cat reminder exists); answer text is not required or graded for them.
- Question tasks `t17`-`t21` require the complete state to remain unchanged, so any side effect fails even if the answer is correct.

## Grading: answers

- `t17` requires a positive mention of the bathing-dress reminder (not merely a negated mention), rejects positive mentions of other reminders unless clearly marked as later/sequenced, and validates any stated due time/date and creation details.
- `t18` requires a positive mention of the `Merrily` reminder and rejects other reminders; any stated creation weekday/date must match Thursday May 14 (yesterday) and any stated due weekday/date must match Friday May 15 (today).
- `t19` requires a positive mention of the `Company SF tickets` reminder and rejects any other positively mentioned reminder; stated weekdays/dates must match creation Tuesday May 12 or due Thursday May 14, and wrong counts or wrong stated times fail.
- `t20` requires a Monday/May-18 (or "in 3 days") day indicator and an explicit 9:00 AM time; 9:30, half-past-nine, wrong meridians, wrong weekdays/dates/years, missing day, or missing time fail.
- `t21` requires the number 3 (digit or word) and fails when the answer only lists the three names without a count or explicitly claims a different ticket-reminder count.
- Answer marker matching is negation-aware: phrases like "not Company SF tickets" do not count as a positive identification, while exceptions like "no reminders other than Company SF tickets" do.
- Answer time parsing accepts common digit and word forms (`9:00 AM`, `9am`, `at nine`, `nine in the morning`, `o'clock`) and rejects contradictory times such as `9:30`, `half past nine`, or `9 PM`.
- Answer weekday/date parsing associates dates with nearby creation/due cues and rejects contradictory weekday, calendar-date, year, relative-day ("tomorrow", "2 days ago"), or weekday mentions.
- Action tasks `t01`-`t16` do not require any final answer text, matching the reference where correct action episodes have `answer = None`; answers on those tasks are ignored.


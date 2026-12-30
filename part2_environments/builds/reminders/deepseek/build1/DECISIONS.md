# Interpretation Decisions

## Clock and calendar
- "Now" is derived from the pre-state: the newest `creation_timestamp` among reminders and messages plus 60 seconds, so the newest recorded event is unambiguously in the past.
- For the supplied pre-state this yields 2026-05-15 09:29:58 America/Los_Angeles.
- `get_current_timestamp` returns that fixed episode clock; it never reads the wall clock.
- Timezone is `America/Los_Angeles` via `zoneinfo`, with a fixed UTC-07:00 fallback if tzdata is unavailable.
- POSIX timestamps are absolute instants; date/time conversion and day boundaries use local Los Angeles wall time (matching the trace example where 2026-05-27 10:00 -> 1779901200).
- `tomorrow` and `yesterday` are local calendar days relative to now.
- Weekday requests ("Tuesday", "Sunday") use the next occurrence at the requested time, allowing today when that time is still in the future.
- "this Saturday" means the nearest coming Saturday, including today when today is Saturday.
- "tomorrow evening" accepts any time from 17:00 through 22:59 tomorrow.
- "5/27" uses the current year, or the next year if May 27 has already passed.
- "in two hours" means now plus exactly 7200 seconds (subject to the same +/-90 s grading tolerance).
- "tonight at 6" and "today at 6 tonight" mean today at 18:00 local time.

## State representation
- `state()` returns a deep copy of the JSON state and preserves the pre-state structure: `REMINDER.columns`, `id_anomalies`, `new`, and `seed`.
- New reminders are appended to `REMINDER.new` as full row dictionaries including `reminder_id`; seed rows are edited or deleted in place.
- New reminder ids are deterministic UUID5 values derived from a per-episode counter plus content and timestamp, not random UUIDs.
- `SANDBOX` and other non-reminder tables are left untouched by tool calls.

## Tool semantics
- `add_reminder` requires a string content and finite numeric timestamp; optional latitude/longitude must be finite numbers or null; creation time is the episode's fixed now.
- `modify_reminder` changes only supplied fields, always resets `creation_timestamp` to now, treats null latitude/longitude as clearing the location, and errors if no optional field is supplied.
- `remove_reminder` deletes the row and returns its id; an unknown id is an error.
- `search_reminder` requires at least one criterion as the tool description states; id, latitude, and longitude match exactly; timestamp bounds are inclusive.
- Content search is case-insensitive and matches if either string contains the other, if every query word appears in the content, or if the SequenceMatcher ratio is at least 0.6.
- Search results are full reminder dictionaries sorted deterministically by due time, normalized content, then id.
- `get_current_location` reads the first `SETTING` row and returns a PermissionError-style error when `location_service` is false.
- `timestamp_to_datetime_info` returns local year, month, day, hour, minute, second, and isoweekday (Monday=1 through Sunday=7).
- `datetime_info_to_timestamp` requires integer fields and rejects invalid calendar values.
- `shift_timestamp` adds integer weeks/days/hours/minutes/seconds, positive or negative.
- Unknown tools, missing or unexpected arguments, wrong types, NaN/infinity, and missing data return `ok=false` with an error string.
- `call` echoes a JSON-safe copy of the arguments and never raises.
- The trace is accepted but not needed for grading: pre/post state already proves state-changing outcomes, and the answer text proves question outcomes.

## Grading choices
- Timestamp equality allows +/-90 seconds; coordinate equality allows +/-1e-4 (about 11 m, enough for rounded coordinates).
- Add tasks require exactly the expected new reminder(s) and no semantic change to pre-existing reminders.
- Content checks use case-insensitive keywords/verbs: passport+renew; chocolate+milk (not "drink"); "recycl" (not "buy"); laundry-to-dryer language; call+grandma; bike/bicycle plus lock/secure (not "buy"); return+swimsuit/bathing suit; water+bill and plumber; call+crown.
- Modification tasks require the same reminder count, the target reminder updated as requested, and every other reminder semantically unchanged; an equivalent remove-and-re-add is accepted.
- Removal tasks compare semantic multisets of reminders before and after, so correct removals are accepted regardless of id mechanics.
- "Upcoming" means the reminder with the smallest `reminder_timestamp` strictly greater than now.
- "Already gone off" means `reminder_timestamp` strictly less than now.
- "Snooze by 30 minutes" means the original scheduled time plus 30 minutes.
- "Same place as my bathing dress reminder" means copying that reminder's latitude/longitude.
- "Right here where I am now" means the current `SETTING` latitude/longitude.
- Additions do not require a location when the user did not request one.
- Answer tasks t17-t21 require the reminder state to be unchanged, so a side-effecting answer fails.
- t17 accepts an answer naming the navy/bathing dress reminder.
- t18 accepts an answer naming the Merrily reminder created yesterday.
- t19 accepts an answer naming the Company SF tickets reminder due yesterday.
- t20 requires both the date (May 18 or Monday) and the time (9:00 or 9 AM).
- t21 requires the number 3 or the word "three".
- t22 is graded conditionally: if no plant reminder falls on this weekend, a Sunday 10:00 plant reminder is required; otherwise the state must be unchanged.
- t23 is graded conditionally: if a feed-the-neighbor's-cat reminder exists, it must be removed; otherwise the state must be unchanged. In the supplied pre-state this means no change.
- t08 requires exactly two new reminders, one at Tuesday 09:00 with "water" and "bill", and one at Tuesday 13:00 with "plumber".
- t15 matches the Warriors reminder by the word "Warrior" in its content.
- An unknown task id returns FAIL from `verify` and raises ValueError from `reset`.
- `EDRIFT_PRE_STATES` selects the pre-state directory; the task index is read from its parent directory (or inside it), with the embedded task-to-file map as fallback.

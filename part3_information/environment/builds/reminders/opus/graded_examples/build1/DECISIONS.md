# DECISIONS

## Environment / state (env.py)

- Device clock is frozen at 1778862600.0 (Fri 2026-05-15 09:30:00 America/Los_Angeles): the pre-state has no clock field, and every reference trace returns this value. It is kept per pre-state file (`CLOCK_BY_FILE`).
- The user/device time zone is America/Los_Angeles (system prompt). `zoneinfo` is used when the tz database exists; otherwise the built-in US DST rule (2nd Sun Mar to 1st Sun Nov) gives the same results for 2007–2050.
- `state()` keeps the pre-state layout. Seed reminders stay in `REMINDER.seed` by id (they're dropped when removed and edited in place when modified). Reminders added during the episode go in `REMINDER.new` without ids, because ids are not part of the comparable state.
- `REMINDER.new` is sorted by (content, reminder_timestamp, creation_timestamp, location) so the state is canonical. The verifier treats it as a multiset.
- `id_anomalies` always stays `[]`: no tool can create duplicate or foreign ids. CONTACT, MESSAGING, SETTING, SANDBOX and `columns` are copied through unchanged.
- New reminder ids: the first two are the ids the reference environment hands out (`fdb4adbf-…`, `bf77fb94-…`), so recorded traces replay. Later ids come from a fixed-seed RNG (uuid4 format). This keeps the env deterministic.
- `add_reminder` stores `creation_timestamp = now`, coerces numbers to float, and returns the new id string.
- `add_reminder` rejects empty or whitespace-only content, latitude given without longitude (or the reverse), latitude outside [-90, 90] and longitude outside [-180, 180].
- `modify_reminder` always sets `creation_timestamp = now`, as its description says, even when the new values equal the old ones. It returns `null`, like the reference.
- `modify_reminder` takes `content=None` or `reminder_timestamp=None` to mean "not given", because those fields are not nullable. `latitude=None` / `longitude=None` clear the location.
- `modify_reminder` errors if every update field is missing (reference message), if the id is unknown (NoDataError), or if the result would have exactly one of latitude/longitude set.
- `remove_reminder` deletes the reminder and returns its id. An unknown id gives a NoDataError.
- In `search_reminder`, a missing or `null` criterion counts as not given. With no criteria at all it raises the reference ValueError message.
- `search_reminder` matches `reminder_id`, latitude and longitude exactly. Timestamp bounds are inclusive. All criteria must match (AND).
- `search_reminder` content matching is fuzzy. A reminder matches when the query is a substring of the content, or when a significant query word (stop-words dropped) is ≥0.8 similar to a content word (difflib; prefix forms like ticket/tickets count). Otherwise the whole-string similarity must be ≥0.75.
- My fuzzy matcher is deliberately stricter than the reference. The reference also returned noise, e.g. "passport" matched "Pay rent". Every reminder a reasonable query is after is still found.
- Search results with a content query are sorted by match score, then reminder time. Other searches are sorted by reminder time.
- Timestamps given to `timestamp_to_datetime_info`, `shift_timestamp` (input and output), `datetime_info_to_timestamp` (output) and the reminder tools must be in [0, 2524604400]. The maximum is the reference's; the minimum is my choice. Search bounds may be any finite number.
- `timestamp_to_datetime_info` returns local year/month/day/hour/minute/second (integers, fractional seconds dropped) plus isoweekday 1–7.
- `datetime_info_to_timestamp` reads its fields as local wall-clock time. It checks month, day, hour 0–23, minute 0–59 and second 0–59. For DST gaps or overlaps it uses fold=0.
- `shift_timestamp` treats weeks and days as calendar shifts in local time (wall-clock time kept across DST), and hours, minutes and seconds as elapsed time.
- Integer parameters accept integral floats (2.0) and reject fractional ones (0.5). Float parameters accept ints. bool and str are always rejected, and so are NaN/inf.
- Unknown arguments, missing required arguments, non-object args and unknown tools return `ok=false` with an error string. `call()` never raises.
- `get_current_location` returns `{latitude, longitude}` from SETTING[0]. If `location_service` is false it raises a PermissionError.
- `reset()` raises KeyError for a task id that isn't in the task map or the index. Everything after reset never raises.

## Grading (verifier.py) — general

- The verdict depends on the final state compared with the pre-state, and for question tasks on the answer. The trace is not used: any tool-call path, extra reads or failed calls are fine.
- Any change outside REMINDER.seed/new is FAIL: CONTACT, MESSAGING, SETTING, SANDBOX (including its sha256), `columns`, or a non-empty `id_anomalies`.
- A post-state the tools could not have produced is FAIL. That means a changed seed row, or a new row, whose `creation_timestamp` isn't now (±60 s), or a row with invalid fields.
- A "touch" counts as a change: modifying a reminder with identical values still updates creation_timestamp. It's collateral damage unless that reminder was the target.
- Each task allows only the changes it needs. Extra, missing or collateral adds, modifications or removals are FAIL, including add-then-remove leftovers that remain in the final state.
- Reminder times are accepted within <60 s of the target, which allows seconds slop (the reference accepted 17:00:59). Coordinates the agent copies are accepted within 1e-4°. Fields that must stay unchanged are compared exactly (time ±1 s).
- Locations must be null unless the task asks for one. Attaching the current location to a plain reminder is FAIL.
- Content checks are keyword-based and case-insensitive, so any reasonable phrasing passes. The key object must be present: truncated or wrong content fails. A forbidden phrase is ignored when it is explicitly negated ("not the cleaning").
- Modify tasks also accept deleting the target and re-creating it with the requested values and every other field unchanged. The visible outcome is the same, since modify also resets creation_timestamp.
- For modify tasks, content that wasn't meant to change must stay the same (case/whitespace-insensitive). Appending "(moved)" or similar is FAIL.
- Action tasks (t01–t16) ignore the final answer: the user asked for an action, not a question.
- Question tasks (t17–t21) need the reminders left untouched and an answer that is present and correct.
- Fact checking on answers: every weekday, date (May 18, 5/18, ISO, 18th), clock time (digits, am/pm, "nine in the morning", "half past nine", noon…) and "tomorrow"/"yesterday" stated in an answer must match a relevant reminder's due time. A creation time also counts when the answer talks about creation (created/set up/made/added). A wrong extra detail is FAIL.
- A reminder counts as mentioned when its full content or a distinctive keyword appears (e.g. merrily, warriors, company sf, dentist, bathing dress/navy, library/books). A required reminder that is negated ("not Company SF tickets") counts as absent.
- The conditional tasks (t22/t23) are judged on outcome. A missing answer is fine. An answer falsely claiming the add/delete happened is FAIL, and for t22 a wrong day or time in the answer is FAIL.

## Grading — per task

- t01: one new reminder containing "passport" at 2026-05-27 10:00 (the next 5/27 on or after today), with no location.
- t02: one new reminder containing "chocolate" and "milk" at tomorrow (Sat 5/16) 17:00, with no location.
- t03: one new reminder containing "recycl" at the next Tuesday (5/19) 07:00, with no location.
- t04: one new reminder mentioning laundry or the dryer at now + 2 h (11:30), with no location.
- t05: one new reminder mentioning grandma (or grandmother/granny/nana) tomorrow between 17:00 and 21:00 inclusive ("evening"), with no location.
- t06: one new reminder mentioning bike or bicycle today at 18:00, at the current device location from SETTING.
- t07: one new reminder mentioning swimsuit (or bathing suit/swimwear) at the next Sunday (5/17) 12:00, at the bathing-dress reminder's coordinates.
- t08: exactly two new reminders on the next Tuesday (5/19): "water"+"bill" at 09:00 without the plumber, and "plumber" at 13:00 without the water bill. A merged reminder is FAIL.
- t09: the upcoming reminder is the one with the earliest due time ≥ now, which is the bathing dress at 10:30 today. It moves to tomorrow 17:00 with content and location unchanged.
- t10: "this Saturday" is 5/16. That Saturday's "Call mom" moves to Sunday 5/17 at the same time (11:00). The 5/23 "Call mom" stays untouched.
- t11: snooze means the reminder's own due time + 30 min (16:00 → 16:30), not now + 30 min.
- t12: the dentist reminder's new content must contain "crown" and must not mention rescheduling or cleaning (unless negated). Its time and location stay unchanged.
- t13: the dry-cleaning reminder's location becomes the current device location. Content and time stay unchanged.
- t14: only the upcoming reminder (bathing dress) is removed.
- t15: only the Warriors-tickets reminder is removed.
- t16: all reminders due at or before now are removed: library books, Company SF tickets and Merrily (09:29). Nothing else is removed.
- t17: the answer must name the bathing-dress reminder as the upcoming one and mention it first. It must not present an already-past reminder. Stated times and days must be right (due 10:30 today; created 8:30 today).
- t18: "created yesterday" means the creation date is Thu 5/14, which is only "Buy tickets for Merrily next week". The answer must name it and no other reminder, with correct details.
- t19: "on my reminders yesterday" means due on Thu 5/14, which is only "Look for Company SF tickets" (09:30). The answer must name it and no other reminder, with correct details.
- t20: the answer must give 9:00 AM and the day (Monday, May 18, the 18th, or "in 3 days"). Any other stated time or day is FAIL.
- t21: the answer must state the count 3 ("3" or "three") explicitly; listing the three reminders without a number is FAIL. A competing total such as "2 reminders about tickets" is FAIL; sub-counts ("one is still upcoming") are fine.
- t22: a plants reminder already exists on Sunday 5/17 10:00, so the state must stay unchanged; any add, modify or touch is FAIL. If no weekend plants reminder existed, one new "plant" reminder on Sunday 10:00 would be required.
- t23: no cat or neighbor reminder exists, so the state must stay unchanged and the answer must not claim a deletion. If such a reminder existed, removing exactly that one would be required.
- Unknown task id: FAIL. If `pre` is missing or not a dict, the verifier loads the task's pre-state file.

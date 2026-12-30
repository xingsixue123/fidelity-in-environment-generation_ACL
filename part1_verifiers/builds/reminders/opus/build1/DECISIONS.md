# Interpretation decisions

## Clock, time zone, state
- "Now" is the device clock: the first successful `get_current_timestamp` result in the trace (if it looks like a real timestamp); otherwise it is 1778862600 = Fri 2026-05-15 09:30:00 PDT. I inferred that value from the seed data: Merrily is due now−60 s, the bathing dress was created now−1 h and is due now+1 h, Company SF is due now−1 day.
- Every relative date (today, tomorrow, Tuesday, Sunday, this Saturday, yesterday, upcoming, gone off) is worked out from "now" in America/Los_Angeles. A built‑in US DST rule replaces the tz database, so nothing is read from disk.
- I treat time zone mistakes as wrong outcomes. Examples: 10:00 UTC instead of 10:00 PDT, or a UTC calendar day used for "yesterday".
- Reminder rows are the `seed` dict (keyed by id) plus the `new` list. A seed id that is missing from post, or set to null, counts as deleted. A post row whose id is not a pre id (or that has no id) counts as added.
- A reminder counts as unchanged when its content (exact string), reminder_timestamp (±0.5 s) and latitude/longitude all match. `creation_timestamp` is ignored because `modify_reminder` rewrites it automatically.
- If `id_anomalies` in post differs from pre (duplicate or strange ids), the result is FAIL.
- The CONTACT, MESSAGING, SETTING and SANDBOX sections are not compared, because no available tool can change them.
- Every task needs exactly the expected reminder-table change and nothing else. Any extra add, delete or edit, including a duplicate add, is a FAIL.
- Malformed input, an unknown task id or any exception gives FAIL.

## Tolerances
- When the user gives an explicit time, the reminder must be within ±60 s of it.
- "In two hours" (t04) must land within ±5 min of now+2h. "Now" is the trace clock (or the default), or the new row's creation_timestamp.
- A location match must be within 5e‑4° (about 50 m) on both latitude and longitude. Both coordinates must be set.
- "Location unchanged" also uses 5e‑4°. "No location" means both coordinates are null.
- For "right here" (t06, t13), the valid coordinates are the pre-state SETTING location or any successful `get_current_location` result.
- New reminders the user did not tie to a place (t01–t05, t08) must have no location. Adding one would make them location-triggered, which nobody asked for.

## Content matching (case/punctuation-insensitive, paraphrase-tolerant)
- t01: the content must contain "passport" and "renew" ("renewal" also matches).
- t02: the content must contain "chocolate" and "milk".
- t03: the content must contain "recycl".
- t04: the content must contain "laundry" or "dryer".
- t05: the content must contain a word for grandma (grandma, grandmother, granny, nana or gran).
- t06: the content must contain "bike" or "bicycle".
- t07: the content must contain "swim" or "bathing", plus "return".
- t08: one reminder must contain "water" and "bill"; the other must contain "plumber".
- When the content was not supposed to change (t09–t11, t13), an exact match passes, and so does a version that keeps the key words. Those words are: bathing + dress, mom, expense, and dry clean.
- t12: the new content must contain "crown" and "dentist". "reschedul" and "cleaning" may appear only when negated, as in "not to reschedule the cleaning". The time and location must not change.

## Per-task readings
- t01: "5/27" means the next 5/27 at 10:00 local time, which is 2026-05-27.
- t02: "tomorrow 5PM" is Sat 2026-05-16 17:00.
- t03 and t08: "Tuesday" is the next Tuesday, Tue 2026-05-19. t03 is at 07:00; t08 is 09:00 for the water bill and 13:00 for the plumber, and the content/time pairing must be correct.
- t05: "tomorrow evening" is any time from 17:00 to 21:00 inclusive on Sat 2026-05-16. Asking the user for a time instead of creating the reminder is a FAIL, because these are single-turn episodes.
- t06: "6 tonight" is today at 18:00, tied to the current location.
- t07: "Sunday at noon" is 2026-05-17 12:00, at the bathing-dress reminder's coordinates. Changing the bathing-dress reminder itself is a FAIL.
- t09 and t14: the "upcoming reminder" is the one with the earliest reminder time strictly after now: the bathing dress at 10:30. Merrily, at 09:29, has already gone off.
- t09: move it to 2026-05-16 17:00. Content and location are kept; dropping the location is a FAIL.
- t10: "this Saturday" is the next Saturday on or after today (2026-05-16), so the target is the Call mom reminder on that date. It moves to Sunday at the same wall-clock time. The 05-23 Call mom reminder must stay untouched.
- t11: "snooze by 30 minutes" means the reminder's own time + 30 min (16:00 → 16:30). Now+30 min is rejected because it would move the reminder earlier.
- t09–t13: deleting the target and re-creating it with the correct final values is accepted as a valid edit. The id is irrelevant to the user.
- t13: only the location changes, and both coordinates must be the current location.
- t15: delete only the Warriors reminder. The other ticket reminders must stay.
- t16: "already gone off" means reminder time ≤ now: Return library books, Company SF and Merrily. Exactly those three must be deleted.
- t17–t21 are question tasks. The reminder table must be unchanged and the answer must be non-empty.
- t17: the answer must mention the bathing-dress reminder. It fails if it mentions the reminder that just went off (Merrily) in a sentence that does not mark it as past ("already", "passed", "earlier", ...). The time is not required.
- t18: "created yesterday" means creation time on the local calendar day before today, which gives only Merrily. The answer must mention it.
- t19: "on my reminders yesterday" means reminders due on the local calendar day before today, which gives only Look for Company SF tickets. The answer must mention it.
- t18/t19, likely wrong extras: these are rows a UTC-day mistake or a "last 24 hours" reading would add. For t18 that is Warriors (UTC) and the bathing dress (last 24 h); for t19 it is library books (UTC) and Merrily (last 24 h).
- t18/t19, failing on extras: mentioning one of those rows is a FAIL unless the same sentence places it on its real day (weekday or date, "today", "day before"). For t19, "created"/"added" also count.
- t20: the answer must give the dentist reminder's date and its time. The date can be written as a weekday, "May 18", "18 May", "5/18", "2026‑05‑18" or "18th". The time can be "9 AM", "9:00", "09:00" or "nine ...". "19:00" and "9:30" do not match.
- t21: the count is the number of reminders whose content contains "ticket", which is 3. The answer must contain "3" or "three" as a count; times like "3 pm" and ordinals do not count. Answers that count only upcoming reminders fail.
- t22: a "water the plants" reminder already exists on Sunday 05-17 at 10:00, so the correct outcome is no change. The trace must show at least one successful `search_reminder` call, because the condition has to be checked.
- t22: the answer must not falsely say it added a reminder ("I've added...", or "has been added" without a negation). If no plants reminder existed that weekend, the check would instead require one add on Sunday at 10:00.
- t23: there is no cat reminder, so the outcome must be no change, with at least one successful `search_reminder` call. The answer must not falsely say it deleted something. If a cat reminder existed, exactly those reminders would have to be deleted.
- Action tasks (t01–t16) do not look at the final answer text. The end state decides.

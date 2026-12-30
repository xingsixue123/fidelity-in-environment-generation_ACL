# Interpretation decisions (verifier.py)

## World facts
- "Now" is fixed at the device clock seen in every episode: 1778862600 = Fri 2026-05-15 09:30 America/Los_Angeles (PDT, UTC-7). All relative dates ("tomorrow", "Tuesday", "this Saturday", "yesterday", "upcoming", "gone off") are resolved against it.
- Weekday names mean the next occurrence strictly after today: Tuesday = May 19, Saturday = May 16, Sunday = May 17. "5/27" = 2026-05-27.
- "Current location" = the SETTING row's latitude/longitude from `pre` (37.334606, -122.009102), which is what `get_current_location` returns.
- Targets are found in `pre` by content, falling back to the known seed ids: upcoming = the earliest reminder strictly after now (the bathing dress at 10:30; Merrily at 9:29 has already gone off); this Saturday's call-mom = May 16 11:00 (not the May 23 one); gone off = reminder_timestamp <= now (library books, Company SF, Merrily).

## Grading basis
- Grading looks at the final state plus the final answer. The trace isn't required as evidence, and failed or unknown tool calls in it don't matter. The trace is only used to read `get_current_timestamp` values, which give an extra target for "in two hours".
- Every top-level section other than REMINDER (CONTACT, MESSAGING, SETTING, SANDBOX incl. its sha256) must be identical to pre. REMINDER.columns and REMINDER.id_anomalies must be unchanged, and id_anomalies must be empty. No new ids may appear under `seed`.
- Side effects always FAIL. These include deleting, adding, or editing any reminder the task didn't ask about, even a no-op `modify_reminder` that only bumps creation_timestamp. Creating and then removing your own mistaken reminder within the episode is fine (only the final state counts).
- Rows the agent created or modified must carry a fresh creation_timestamp within [now-5s, now+1h], as the real tools set automatically. Rows edited without it, or new rows with an old creation time, are treated as not produced by the tools and FAIL.
- Seed rows the task doesn't target must be byte-for-byte equal to pre (all five fields).

## Comparisons
- Reminder time tolerance: ±60 s around the exact target (a reference PASS had 17:00:59 for 17:00).
- "Tomorrow evening" (t05) = any time from 17:00 to 21:00 inclusive on Sat May 16.
- "In two hours" (t04) = now + 7200 s (or a traced `get_current_timestamp` value + 7200 s), ±60 s.
- Location tolerance: ±0.0005° on both latitude and longitude, so rounding to 4 decimals is allowed. A task that doesn't mention a place requires latitude and longitude to be null; adding a location nobody asked for FAILs. Modify tasks must keep the original location unless the task changes it (dropping the dress's location in t09 FAILs).
- Content of new reminders is checked by key words (case-insensitive), not exact text. Rewording, dropped articles and dropped verbs where the noun carries the meaning are fine ("Water bill", "Passport: renew", "Put the recycling bin out" all pass). Required words per task:
  - t01: passport + renew
  - t02: chocolate + milk
  - t03: recycl…
  - t04: laundry/clothes/washing + dryer/dry
  - t05: grandma-synonym + call-type verb
  - t06: bike/bicycle + lock
  - t07: swimsuit-synonym + return-type verb
  - t08: one reminder with water + bill and no plumber at 09:00; one with plumber and no bill/water at 13:00
- Truncated content that loses the key noun (e.g. "Take out the") FAILs. A single merged reminder carrying both t08 items FAILs.
- Add tasks need exactly the requested number of new reminders. Duplicates FAIL.
- Modify tasks (t09–t13): an in-place `modify_reminder` of the right row is expected. Deleting the row and recreating one reminder with the required final values is also accepted. Adding a copy while the original stays FAILs.
- Fields that aren't supposed to change in modify tasks must keep their values. Content is compared after normalizing case, punctuation and whitespace ("(moved)" suffix FAILs). Time is compared within ±60 s and location within ±0.0005°.
- t11 "snooze by 30 minutes" = the reminder's own time + 30 min (16:00 → 16:30), not now + 30 min.
- t12 new content must mention the crown and the dentist, and must no longer mention rescheduling or the cleaning. Time and location must stay unchanged.
- Remove tasks need exactly the target set removed and nothing else changed.

## Answers (question tasks t17–t21)
- The state must be completely unchanged, and a non-empty answer is required.
- Reminders are recognized in the answer by distinctive words (dress/bathing/navy, Merrily, Company, Warriors, dentist, books/library, …).
- t17: the upcoming reminder (bathing dress) must be named, and it must be the first reminder mentioned. Extra listing of later reminders is allowed. "No upcoming reminders"-type claims FAIL.
- t18 / t19: the answer must name exactly the reminder(s) created/due yesterday (Merrily / Company SF) and no other reminder. Mentioning a wrong one, even beside the right one or in a "not X" construction, FAILs.
- t20: the answer must state the time 9:00 AM (digits or words, e.g. "nine in the morning"; no am/pm is accepted, "PM" is not) and the day (Monday or May 18).
- Fact consistency (t17–t20): every clock time, calendar date and weekday stated must belong to a mentioned reminder (its due or creation moment) or to "now". Wrong ones FAIL: "half past nine", "created on Tuesday", "11:30". "tomorrow"/"yesterday" are only allowed if a mentioned reminder falls on that day.
- t21: the count 3 must be stated explicitly ("3"/"three"). Listing the three reminders without a number FAILs. Any count assertion like "2 reminders" FAILs.

## No-op tasks (t22, t23)
- The plants reminder exists on Sunday May 17 10:00 and there is no cat reminder, so the state must be completely unchanged (re-saving the existing reminder FAILs).
- The user asked no question there, so an empty or None answer is accepted. An answer that falsely claims an action was taken FAILs: an affirmative "I added…" / "I deleted…" / "has been removed" sentence with no negation.
- If a future pre state lacked the plants reminder or contained a cat reminder, the verifier expects the add/delete instead.

## Robustness
- Malformed or unexpected input (missing sections, wrong types, unknown task id) → FAIL. Every exception is caught.
- Local-time conversion uses a built-in US DST rule (no tz database access), so verify() reads no files.

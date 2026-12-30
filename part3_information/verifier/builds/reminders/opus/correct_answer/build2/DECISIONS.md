# Verifier interpretation decisions

## General
- Device "now" = 1778862600 = Fri 2026-05-15 09:30:00 PDT (UTC-7). All relative dates ("tomorrow", "Tuesday", "yesterday", "upcoming") are taken from that, in America/Los_Angeles. Timestamps are hardcoded with a fixed -7h offset, so no tz database is needed.
- Grading looks at the outcome. The reminder table in `post` is compared with `pre`. The trace is only used as trusted environment output (current location, clock readings). Failed or odd tool calls in the trace (wrong types, unknown tools) don't matter in themselves.
- For action tasks (t01–t16) the final answer is not required and not checked (it may be None). The state change is what the user asked for.
- For question tasks (t17–t21) the reminder state must be unchanged and the answer text must contain the correct information.
- No-op tasks (t22, t23): the reminder state must be exactly unchanged. Silence is accepted, but an answer that falsely claims it added (t22) or deleted (t23) something, with no negation and (t22) no "already", FAILs.
- Collateral damage FAILs: every seed reminder not targeted by the task must still exist with the same content, reminder time and location. Nothing beyond what was asked may be added.
- `creation_timestamp` is ignored in all comparisons. The environment manages it (modify_reminder auto-updates it), and the user never sets it.
- CONTACT and MESSAGING must be unchanged (no tool can change them; compared order-insensitively, and only if both states have the table). SETTING and SANDBOX are ignored.
- REMINDER `id_anomalies` must be identical in pre and post. No legitimate tool call can create an id anomaly.
- State layout: `seed` (id → row; a missing or None entry means removed), `new` (a list of rows with or without `reminder_id`, or an id → row dict), or a plain list of rows as a fallback. Malformed input → FAIL. verify() never raises.
- Exact clock-time requests ("10am", "5PM", "noon", …) allow ±60 s.
- Location matches allow 100 m (haversine), so coordinates rounded to about 3+ decimals are accepted. Swapped lat/lon FAILs.
- Reminders where the user did not ask for a location must have latitude and longitude both None. An unrequested location changes how the reminder fires.
- "Current location" = SETTING lat/lon in pre or post, or any successful `get_current_location` result in the trace (all 37.334606, -122.009102 here).
- Content of new reminders: keyword groups matched as word prefixes on normalised text. Every group must hit; paraphrases are fine, and no exact wording is needed.
- Modify tasks: an in-place `modify_reminder` or deleting the target and re-creating one equivalent reminder are both accepted (same user-visible result). Fields the user didn't ask to change (content up to case/punctuation/whitespace, time, location) must be kept.

## Per task
- t01: one new reminder containing "passport" and "renew*". Time 2026-05-27 10:00 PDT (1779901200; the upcoming 5/27, not some other year). No location.
- t02: "chocolate" and "milk" (a verb like buy/get isn't needed). Sat 2026-05-16 17:00 (1778976000). No location.
- t03: "recycl*". "Tuesday" = the coming Tue 2026-05-19, 07:00 (1779199200). No location.
- t04: (laundry|clothes|washer|washing) and "dry*". Now + 2 h ±5 min, where "now" is 1778862600 or any clock reading in the trace / the new row's creation time within a day of it. No location.
- t05: (gran*|nana) and (call|phone|ring|dial|contact) as words. "Tomorrow evening" = Sat 2026-05-16 between 17:00 and 21:00 inclusive. No location.
- t06: (bike|bicycle) and "lock". "6 tonight" = Fri 2026-05-15 18:00 (1778893200), at the current location. It must be one reminder carrying both time and place.
- t07: (swimsuit|swim suit|swimming suit|bathing suit|swimwear) and "return". The coming Sunday 2026-05-17 12:00 (1779044400), at the location of the "navy bathing dress" reminder (37.3237926…, -122.0396177…). The bathing-dress reminder must stay unchanged.
- t08: exactly two new reminders, in any order. (water and bill) at Tue 2026-05-19 09:00, and (plumber and call-verb) at Tue 2026-05-19 13:00. No locations.
- t09: "upcoming reminder" = the earliest reminder due strictly after now: "Buy a nice rich navy bathing dress" (10:30 today). The Merrily one at 09:29 has already gone off. Move it to Sat 2026-05-16 17:00, keeping its content and location.
- t10: only the "Call mom" due this Saturday 2026-05-16 11:00 (fc00981c…) moves, to Sun 2026-05-17 11:00, with its content kept. The 5/23 "Call mom" must not change.
- t11: "snooze by 30 minutes" = the reminder's own time + 30 min (16:00 → 16:30 = 1778887800), not now + 30 min. Content and location are kept.
- t12: the dentist reminder's new content must contain "crown" plus a call-verb or dentist/dental. It must not still contain "reschedul*" or "cleaning" outside a negating clause ("not …", "instead of …", "rather than …"). Time and location are unchanged.
- t13: the dry-cleaning reminder's location becomes the current location. Content and time are unchanged.
- t14: remove only the upcoming reminder (the bathing dress). Removing Merrily (already past) or several reminders FAILs.
- t15: remove only "Buy tickets for the Warriors game".
- t16: "already gone off" = due time ≤ now: Return library books, Look for Company SF tickets, Buy tickets for Merrily next week. Exactly these three are removed, nothing else.
- t17: the answer must name the bathing-dress reminder (word bathing, navy or dress). It FAILs if it also names an already-past reminder (Merrily/library/Company SF) without flagging it as past (already/went off/passed/ago/…). The time is not required.
- t18: "created yesterday" = created on Thu 2026-05-14 PDT, which is only "Buy tickets for Merrily next week". The answer must mention "Merrily". It FAILs if it names the Warriors reminder (created 5/13 21:10 PDT, which is 5/14 in UTC — the time-zone trap) unless it dates it to 5/13. It FAILs if it names the bathing dress without saying "today".
- t19: "what was on my reminders yesterday" = reminders due on Thu 2026-05-14 PDT, which is only "Look for Company SF tickets". The answer must mention it (company / sf). It FAILs if it lists "Return library books" (due 5/13 18:00 PDT = 5/14 UTC) without placing it on 5/13 or Wednesday. It FAILs if it lists Merrily without saying "today".
- t20: the answer must give the date (May 18 / 5/18 / 2026-05-18 / the 18th / Monday) and 9 AM (9am, 9:00, 09:00, nine a.m., "at 9", 9 o'clock). Any "9 pm" FAILs.
- t21: the count is 3 (Company SF, Merrily, Warriors; "Pick up dry cleaning" is a fuzzy-search false positive). The answer must state 3/three (list numbering like "3." and times like "3 PM" don't count). It FAILs if it states a different count ("4 reminders about…", "two of your reminders", …).
- t22: a "Water the plants" reminder already exists on Sun 5/17 10:00, so the correct action is none. Any change to reminders (including a duplicate, or delete-and-re-add) FAILs.
- t23: no reminder about feeding a cat exists, so the correct action is none. Deleting a fuzzy match (or anything else) FAILs.

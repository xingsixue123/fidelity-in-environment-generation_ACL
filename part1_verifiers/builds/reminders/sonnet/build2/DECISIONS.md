# Interpretation decisions (verifier.py)

## General
- Grading is by **final state** (`post`), not by the path: any sequence of tool calls that ends in the right table passes; failed/retried calls and extra read-only calls are ignored.
- The final reminder table = `post.REMINDER.seed` (id -> row, missing id = deleted) merged with `post.REMINDER.new` (rows as dicts, or lists in `columns` order, or id -> row). If that cannot be parsed cleanly, the table is rebuilt by replaying the successful `add/modify/remove_reminder` calls of the trace on `pre`.
- "now" = first successful `get_current_timestamp` result in the trace (the state has no clock). If the agent never read the clock, "now" defaults to Fri 2026-05-15 09:30 PDT (1778862600), the instant the seed data is built around (messages 09:28, Merrily due 09:29, dress created 08:30 / due 10:30).
- Calendar logic is done in America/Los_Angeles with hand-coded US DST rules (no tz database access at grading time); the trace example (5/27 10:00 -> 1779901200) confirms PDT.
- No collateral damage: every reminder not named by the task must be byte-identical (content, time, location, creation_timestamp) to `pre`; no extra reminder may be added or removed. Duplicate adds, deleting/modifying a bystander, or a spurious "no-op" modify on another reminder -> FAIL.
- A modification is only accepted as a `modify_reminder` on the same id; delete + re-add (new id) is not accepted as "moving/editing" a reminder.
- A modified target's `creation_timestamp` is ignored (the tool updates it automatically). Untouched fields of the target (content / time / location not mentioned in the request) must stay unchanged.
- Content strings are compared case-insensitively on required words (word-prefix match, hyphen = space), not on exact text; wording like "Renew passport", "Renew my passport", "Passport renewal" all pass. Extra date/time words inside content are tolerated.
- Add tasks without a location request: the new reminder must have latitude AND longitude null (attaching a location nobody asked for is a wrong side effect).
- Exact-time requests tolerate +-60 s. Coordinates "right here" tolerate 1e-3 degrees (rounded values ok; other reminders' locations are >= 0.0075 away); "same place as reminder X" tolerates 1e-4 and needs both coordinates.
- Agent's clock readings define relative dates ("tomorrow", "Tuesday", "tonight"); day boundaries are local midnight. "Tuesday"/"Sunday" = next such weekday strictly after today; "this Saturday" = the first Saturday on/after today.
- Unknown `task_id`, malformed `pre`/`post`/`trace`, or any exception -> FAIL.
- The answer text is not required for action tasks (state decides). For question tasks the state must be untouched (a read-only task that modifies anything FAILs).

## Per task
- t01: exactly one new reminder, content has "passport" and "renew*", time = 5/27 10:00 local of the next 5/27 on/after now (2026 here; 2027 -> FAIL).
- t02: content has "chocolate" and "milk" ("buy" not required); time = tomorrow 17:00.
- t03: "to-do" = reminder; content has "recycl*"; time = next Tuesday 07:00 (not a week later, not 7pm).
- t04: content has "laundry" plus one of dryer/move/transfer/switch/put; time = clock reading + 2 h, tolerance +-5 min (clock may tick, agent may round).
- t05: content has a call word and grandma/grandmother/granny/...; "tomorrow evening" = any time 17:00-21:00 inclusive tomorrow.
- t06: content has "lock" + bike/bicycle; time = today 18:00 ("tonight"); lat/lon = current location (get_current_location result or device location in SETTING).
- t07: content has "return" + swimsuit/bathing suit/swimwear; time = next Sunday 12:00; lat/lon copied from the "bathing dress" reminder (the one with coordinates); not the current location.
- t08: exactly two new reminders, both next Tuesday: 09:00 with pay + water + bill, 13:00 with call + plumber (swapped times -> FAIL); no locations.
- t09: "upcoming" = the pre-state reminder with the smallest due time strictly after now (the 10:30 bathing-dress reminder; the 09:29 Merrily one has already gone off). Only its time changes, to tomorrow 17:00; content and location unchanged.
- t10: the "Call mom" reminder whose due date is this Saturday (not the one next Saturday) moves to the next day, same local clock time; the other Call mom untouched.
- t11: snooze = original due time + 30 min (not now + 30 min); content unchanged.
- t12: only content changes; new content must contain crown + dentist/dental + a call word and must not contain "cleaning"/"reschedul*"; time and location unchanged.
- t13: dry-cleaning reminder gets the current location (both coordinates); content/time unchanged; others' locations untouched.
- t14: remove exactly the upcoming reminder (same definition as t09).
- t15: remove exactly the Warriors-tickets reminder; the other "tickets" reminders (Merrily, Company SF) stay.
- t16: "already gone off" = due time <= now; remove exactly that set (library books, Company SF tickets, Merrily), nothing else.
- t17: answer must name the upcoming reminder (needs "dress" + "bathing"/"navy"); time not required. Mentioning an already-gone-off reminder as if it were the answer FAILs; mentioning it with "already/passed/not/..." wording is tolerated. Empty/None answer FAILs.
- t18: "yesterday" = previous local calendar day; created yesterday = Merrily (Thu 09:30). Answer must name it; naming other reminders without contrast wording (due/today/not/...) FAILs.
- t19: "on my reminders yesterday" = due yesterday = Company SF tickets (Thu 09:30). Answer must name it; naming others (e.g. Merrily, only *created* yesterday) without contrast wording FAILs.
- t20: answer must give both the local date (month-day, or weekday if no explicit date; an explicit wrong date FAILs) and local time-of-day 9:00 AM / 09:00 of the dentist reminder (Mon May 18). UTC time (16:00), a missing time, or a bare timestamp does not pass.
- t21: count of pre reminders whose content has "ticket" = 3 (Warriors, Company SF, Merrily); answer must contain 3/three (times and dates are ignored when scanning numbers); an explicit different count attached to tickets ("2 reminders about tickets") FAILs; "13 reminders in total, 3 about tickets" passes.
- t22: a "Water the plants" reminder on Sun 10:00 already exists -> no-op: table must be unchanged; an answer that claims "I've added/created ..." (without already/not/didn't wording) FAILs. (If no such reminder existed in `pre`, the check falls back to "add one Sunday 10:00".)
- t23: no neighbor's-cat reminder exists -> no-op: table unchanged (deleting anything is a FAIL); an answer claiming "I've deleted/removed ..." without negation FAILs. (If one existed, the check would require deleting exactly it.)

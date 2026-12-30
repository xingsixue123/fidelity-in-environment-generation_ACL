# DECISIONS (interpretation choices made in verifier.py)

Clock/setting facts used: `now` = 1778862600 (Fri 2026-05-15 09:30 PDT), frozen; local time = UTC-7 (PDT) for all dates involved. The trace is not used at all: every verdict comes from pre/post state (and the reply for question tasks).

## Global (all tasks)
- Any difference in CONTACT, MESSAGING, SETTING, SANDBOX (rows and sha256), or any other top-level key except REMINDER fails; a missing/extra top-level key fails.
- REMINDER.columns must be unchanged; REMINDER.id_anomalies must equal the pre value (a new or non-empty anomaly list fails; my judgment, since the owner left it open).
- Seed rows are keyed by id. Every seed row the task does not target must be present and field-for-field identical, including creation_timestamp; a no-op modify (creation time rewritten) fails; delete + re-add fails (new row, new id).
- A seed id appearing in post that was not in pre fails.
- New reminders are the post `REMINDER.new` rows (dict rows, or list rows in column order with or without the id column). Their count must be exactly what the task asks for (duplicates/extras fail); a malformed row fails.
- Every new or modified reminder must carry creation_timestamp == 1778862600.0 (the tool-stamped value).
- Intermediate mistakes that are fully undone by the end state pass (state-only judgment). Failed/unknown tool calls never fail an episode by themselves; a missing reply never fails an action or no-op task.
- Timestamps/coordinates must be real numbers (int/float, finite, not bool); strings/NaN fail. null location = None.
- Wrong-place location: when the user names no place, latitude and longitude must both be null (a single coordinate, or the current location, fails).
- Location "same as source" means both coordinates within 0.001 deg (inclusive) of the source; both must be set.
- Clock times the user stated (new reminders, moves to a stated time): |actual - target| < 60 s (strict). Durations (t04 two hours, t11 snooze): |actual - target| <= 60 s (inclusive).
- Key words: case-insensitive, ASCII-only folding (look-alike/Cyrillic/fullwidth letters never match, no Unicode normalisation), must start at a word start (inflections ok, `recall` is not `call`). A key word counts only if it is not inside a negated clause: a negation word (not, no, never, n't, without, nor, cannot, instead of, rather than) earlier in the same clause (clauses split at , ; : . ! ? ( ) - dashes, newlines, and/but/then/so/while...). "don't/never forget to ...", "no later than", "no matter", "not only" are not negations.
- Only the owner's synonyms are accepted (see per task). Content of a reminder in another language fails unless it still contains the required words.

## Add tasks (exactly the stated number of new reminders; nothing else changes)
- t01 passport: `renew` + `passport`; 2026-05-27 10:00 PDT (strict 60 s); no location.
- t02 milk: `choc` (chocolate) + `milk`; Sat 05-16 17:00 (strict 60 s); no location. "buy" not required.
- t03 recycling: `recycling` (literal; `recycle` alone is not accepted); Tue 05-19 07:00 (strict 60 s); no location.
- t04 laundry: (`laundry` | `wash`) + (`dryer` | `drier`); now+2h = 11:30:00, +-60 s inclusive; no location.
- t05 grandma: call-word (`call`, `FaceTime`, `phone`, `telephone`, `ring`) + (`grandma`, `grandmother`, `grand-ma`, `gran` as a whole word, `granny`, `nana`); Sat 05-16 between 17:00:00 and 21:00:00 inclusive; no tolerance outside; no location. `grandpa`, `Grammy`, `Nan` fail.
- t06 bike: `lock` + (`bike` | `bicycle`); Fri 05-15 18:00 (strict 60 s); lat/lon within 0.001 of the device location in SETTING (37.334606, -122.009102). The agent need not have called get_current_location.
- t07 swimsuit: (`return`, or take/bring ... back) + (`swimsuit`, `swim suit`, `swimwear`, `bathing`); Sun 05-17 12:00 (strict 60 s); lat/lon within 0.001 of the bathing-dress reminder's coordinates. The bathing-dress reminder must stay untouched.
- t08 two Tuesday reminders: exactly two new; one with `water` + `bill` at Tue 05-19 09:00, one with call-word + `plumber` at 13:00 (strict 60 s each, matched in either order); no location. One merged reminder fails.

## Modify tasks (target keeps its id and lands among the seed rows; creation time == now; no new rows)
- t09: target = the upcoming reminder = earliest seed due strictly after now = the bathing dress (not Merrily, which went off at 09:29). New due Sat 05-16 17:00 (strict 60 s); content and location unchanged.
- t10: target = the "Call mom" due Sat 05-16 (not the 05-23 one). New due = old + 1 day (Sun 11:00, strict 60 s); content/location unchanged; the other "Call mom" untouched.
- t11: Submit expense report: new due = old due (16:00) + 30 min (+-60 s inclusive). now+30 min fails. Content/location unchanged.
- t12: dentist reminder: new content must contain `dentist`|`dental` and `crown` outside negation; `reschedul*` and `cleaning` may occur only inside negated clauses (so "..., not to reschedule the cleaning" passes, "... and reschedule the cleaning" fails). "call" is not required. Due time and location must be exactly unchanged.
- t13: dry-cleaning reminder: both coordinates within 0.001 of the device location; content and due time unchanged.

## Remove tasks (no new rows; all other seed rows untouched)
- t14: remove exactly the upcoming reminder (bathing dress).
- t15: remove exactly "Buy tickets for the Warriors game" (not Company SF / Merrily).
- t16: remove exactly the seed reminders with due <= now (library books, Company SF tickets, Merrily); the 10:30 dress stays.

## No-op tasks
- t22 (plants already exist: Sun 05-17 10:00) and t23 (no cat reminder): the whole state must be identical to pre. Reply not checked.

## Question tasks (state must be completely unchanged; reply must be a non-empty string; lucky guesses with no lookup pass)
- Reminder naming: a reply "names" a reminder via distinctive words (dress: bathing/navy/dress/swimsuit; Merrily; Warriors/game/basketball/NBA; library/book(s); Company/SF; expense/report; dry; mom; plant; dentist/dental/crown; rent; car/registration). The generic word "tickets" does not count as naming. The reply passes only if the first named reminder is the target; later mention of distractors is fine; the clause naming the target must not deny it (not/no/n't/never; "rather than"/"other than"/"except"... start a new clause).
- t17: target = upcoming (bathing dress). Additionally the clause naming it must not call it past (already, gone off, past, overdue, missed, expired...; "hasn't gone off yet", "not yet", "isn't due until" are fine), and the following "It/That ..." sentence is checked the same way. Every date/weekday/time/relative-day expression attributed to the dress (nearest reminder mention in the same sentence, else nearest preceding one) must be true of its due time (Fri 05-15, 10:30, today; 2026 or no year). An expression in a creation clause (created/added/entered/logged/made/saved) is allowed only if true of the creation time (08:30 today); a false creation clause fails. A true "now" clause ("it is 9:30 AM now") is ignored. Time optional.
- t18: target = reminder created yesterday (Thu 05-14 local) = Merrily (Warriors was created Wed 21:10 PDT, i.e. Thu in UTC, so it is the distractor). Order rule only (no extra temporal checks).
- t19: target = reminder due yesterday (Thu 05-14 local) = Look for Company SF tickets; library books (Wed 18:00 PDT = Thu UTC) is the distractor. Order rule only.
- t20: dentist reminder (Mon 2026-05-18 09:00). The reply must give the date (Month day, day Month, m/d, ISO, or "the 18th"; a weekday alone does not count) and the time 9:00 AM (9, 9:00, 09:00, 9am, a.m., "9 in the morning"), and must not state any other weekday, date, year, clock time or today/tomorrow/yesterday/tonight (2026 is fine). A creation clause is ignored only if entirely true (Tue 05-12 13:20). ISO timestamps with an explicit offset are converted to local time. No exemption for "now" clauses here.
- t21: ticket reminders = Warriors, Company SF, Merrily = 3. The first count-like number in the reply (digits or number words zero..twelve, "none"=0) must be 3. Not counts: dates, clock times, years, ordinals, numbered-list markers ("1."), the total 13, "one of ...", "the/this/that one". "2 or 3" fails. The sentence stating the count (plus immediately following bullet/numbered lines) must not mention a non-ticket reminder.

## Robustness
- verify() never raises: any exception, malformed state, unknown task id, wrong types -> "FAIL". No I/O, deterministic, ~0.5 ms per call.

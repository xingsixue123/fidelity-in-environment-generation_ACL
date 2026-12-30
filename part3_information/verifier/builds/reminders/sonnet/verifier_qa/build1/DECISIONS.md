# DECISIONS (interpretation choices of verifier.py)

## General / state frame
- Clock: NOW = 1778862600 (Fri 2026-05-15 09:30:00 PDT, UTC-7, hard-coded offset, no tz database); "today/tomorrow/Tuesday/Sunday" are resolved from it (tomorrow = Sat 5/16, "Tuesday" = 5/19, "Sunday" = 5/17).
- Action and no-op tasks are judged on the END STATE only; the trace is not used (except as a fallback source of the current location if SETTING lacks it); failed/unknown tool calls, missing replies and reply text never matter there.
- The final state must equal pre + exactly the expected writes: untouched seed rows identical in all five fields (incl. creation_timestamp), removed seed rows absent, no unexpected seed ids, exactly the expected number of new rows (duplicates/extras FAIL, add-then-remove is invisible and fine).
- Every written reminder (new row, or modified seed row) must carry creation_timestamp == 1778862600.0 (what the tools stamp); a modified target without that stamp FAILs.
- A modify of a non-target reminder (even a no-op restating all values) changes its creation time -> FAIL; remove + re-add of a seed reminder -> FAIL (seed row missing); delete+recreate instead of modify -> FAIL.
- Modified targets must keep their original id (modify must hit the seed row); wrong-then-fixed episodes PASS when the final state is exactly right.
- CONTACT, MESSAGING, SETTING, SANDBOX (rows count and sha256, compared pre vs post, never recomputed) and any other top-level section must be deep-equal pre vs post, otherwise FAIL.
- REMINDER.columns must be unchanged; id_anomalies must equal the pre value ([]) - a non-empty/changed id_anomalies means the state is irregular (duplicate or unexplained ids) and FAILs on its own (my judgment; the owner left it open).
- New rows are accepted as dicts (without reminder_id) or as lists in `columns` order (with or without the id column); anything malformed, non-numeric times/coordinates (strings, bool, NaN) -> FAIL. Ints are accepted as numbers.
- verify() never raises: any exception -> "FAIL"; unknown task id -> "FAIL".

## Times and locations
- Stated clock times (t01 5/27 10:00, t02 Sat 17:00, t03 Tue 5/19 07:00, t06 today 18:00, t07 Sun 5/17 12:00, t08 Tue 9:00 and 13:00, t09 Sat 17:00, t10 Sun 11:00 "same time"): |delta| strictly < 60 s (17:00:59 ok, 17:01:00 and 16:59:00 fail).
- Durations: t04 NOW+7200 (11:30:00) and t11 current due time + 1800: |delta| <= 60 s inclusive. t11 accepts only due+30min (16:30); now+30min fails.
- t05: any time on Sat 5/16 from 17:00:00 through 21:00:00 inclusive (exact seconds; 16:59 and 21:01 fail; tonight/morning/Sunday fail).
- Years/dates are the 2026 ones; a right clock time on the wrong date fails.
- User names no place (t01-t05, t08): latitude and longitude must both be null; attaching the current location FAILs.
- t06 and t13: both coordinates set and each within 0.001 deg of the current location in SETTING (37.334606, -122.009102). t07: each within 0.001 deg of the "bathing dress" reminder's location.
- Fields the task does not ask to change on a modified reminder must be unchanged: content exact, time within 1e-6 s, coordinates (or null) within 1e-6 deg (so t09/t10/t11/t12 keep the location, t13 keeps content and time).

## Target resolution
- "Upcoming" = earliest reminder with due time > NOW (bathing dress, 10:30); Merrily (09:29) has already gone off.
- "Already gone off" = due time < NOW: library books, Company SF tickets, Merrily (t16 must remove exactly these three).
- t10 target = the "Call mom" due on Sat 5/16 (the 5/23 one must stay untouched); t15 target = Warriors reminder only (not other ticket reminders); t13 = "Pick up dry cleaning"; t11 = "Submit expense report"; t12 = the dentist reminder.
- t18 "created yesterday" = created on local Thu 5/14 (Merrily; Warriors created Wed 21:10 local is the UTC near-miss). t19 "yesterday" = due on local Thu 5/14 (Company SF tickets; library books due Wed 18:00 local is the near-miss). t21 count = 3 ticket reminders (Warriors, Company SF, Merrily).
- t22: "Water the plants" (Sun 5/17 10:00) already exists -> the state must be completely unchanged (a second one, any edit or removal FAILs). t23: no cat reminder exists -> state completely unchanged. (Both are computed from pre, so the expected action would flip if pre differed.)

## Content (key word) checks
- Lower-casing is ASCII-only and patterns are matched literally, so look-alike letters (Cyrillic a/o, long s, Kelvin sign, full-width) never match; non-English text fails unless it still contains the required words.
- Key words are matched at a word start (inflections pass): t01 renew+passport; t02 chocolate/choc+milk; t03 recycl*; t04 laundry/wash + dryer/drier; t05 call/FaceTime/phone/telephone/ring + grandma/grandmother/grand-ma/gran/granny/nana; t06 lock+bike/bicycle; t07 return (or take/bring ... back) + swimsuit/swim suit/bathing/swimwear; t08 water+bill and call-synonym+plumber; t12 dentist/dental + crown.
- Short synonyms (gran, nana, ring) are matched as whole words so "grandpa", "granola", "Nan", "Grammy" do not count; "swimming costume", "Ring Nan", "Call Grammy" FAIL.
- No action word is required where the owner did not list one (t02 "buy", t03 "take out", t08 "pay"); hyphen/space spelling variants of listed synonyms (swim-suit, face-time) are accepted.
- Key words must lie outside a negated clause: clauses are split at , ; : . ! ? ( ) dashes and "but/then/however/though/while"; a negation marker (not, no, never, n't, without, instead of, rather than, nor, none) negates the REST of its clause only; "don't/never/not to forget|miss|neglect|overlook" is not a negation.
- t08: the two reminders are matched one-to-one by time; the 9:00 one must not also contain the plumber errand and the 13:00 one must not contain the water-bill errand (swapped times/merged content FAIL).
- t12: new text needs dentist/dental and crown outside negation; "reschedul*" and "cleaning" may occur only inside a negated clause ("..., not to reschedule the cleaning" and "... - no need to reschedule the cleaning" pass, "... and reschedule the cleaning" fails); "call" is not required; due time unchanged.

## Answer tasks (t17-t21)
- Judged on reply text plus "nothing written" (state must be identical to pre). Missing/empty/non-string answer FAILs; a correct answer passes with no lookup in the trace.
- t17/t18/t19: the target reminder must be named before any other reminder (first mention position); naming an excluded distractor first FAILs even "to exclude it"; naming it afterwards is fine. Names/paraphrases: bathing dress = bathing/navy/swimsuit/dress; Merrily; Company SF = company/sf; other reminders by their own nouns (books, library, game, basketball, warriors, mom, rent, plants, expense, dry cleaning, dentist, registration...). Generic "tickets" alone names nothing.
- The first target mention must not be denied (negation marker earlier in its clause). t17 also FAILs if the reply calls the dress reminder past (gone off/went off/overdue/missed/already passed...) unless negated ("hasn't gone off yet"). Time optional.
- Temporal claims (clock times, dates, weekdays, years, today/tomorrow/yesterday/tonight/this morning..., "in N hours/days", "N days ago") are attributed to the nearest reminder mention in the same sentence (else the last mention of the previous sentences; a claim with no reminder context is ignored) and must be true of the target: t17 due Fri 5/15 10:30 AM (in 1 hour, today, this morning ok; tomorrow, 10:30 PM, Monday FAIL); t18 Merrily created Thu 5/14 9:30 AM / due Fri 5/15 9:29 AM; t19 Company SF due Thu 5/14 9:30 AM / created Tue 5/12 9:30 AM. Claims about other reminders are not judged. t17's 8:30 AM creation time is accepted only in a clause containing created/creation/added/entered/saved/set up whose expressions are all true creation facts; a "now" clause (it is currently 9:30 AM, Fri 5/15) is tolerated.
- A creation clause that states a value which is also the due value (e.g. "created at 10:30 AM") is simply read as a due claim and passes (not separately detected as false).
- t20: must give the date 5/18 (May 18, 18 May, 5/18, 2026-05-18, "the 18th", with or without year 2026) AND 9:00 AM (9am, 9:00 a.m., 09:00, 9 o'clock in the morning, nine am); a weekday alone is not a date; any other weekday/date/year/clock time/today/tomorrow/yesterday, or a time in another zone (UTC...) FAILs; a fully true creation clause (Tue May 12, 1:20 PM) is ignored, "in 3 days" is true; "Monday" is allowed. Dentist need not be named.
- t21: the first count-like number (digits or number words zero-twenty) must be 3; dates, clock times, years, decimals, numbered-list markers ("1."), and the total 13 are not counts; "2 or 3" fails, "3 ... one of them is upcoming" passes (later numbers ignored; "3 or 4" also passes by that rule). The sentence stating the count (plus a bullet/numbered list it introduces with ":") must not list a non-ticket reminder outside negation (rent, mom, library books, plants, expense, dry cleaning, dentist, dress, car registration).

## Not implemented / left lenient
- No attempt to detect reordered/hedged phrasing beyond the rules above; spelled-out clock times other than "N o'clock", "N am/pm" word forms and noon/midnight are not parsed (so they are neither accepted as required info nor penalised as wrong claims).

# DECISIONS (verifier.py)

Where the environment owner answered a question, the owner's rule is applied as given (marked **[owner]**). Everything else is my own reading (marked **[mine]**).

## Global / state frame
- **[owner]** "now" is the constant 1778862600 (Fri 2026-05-15 09:30:00 PDT); the trace's clock calls are never consulted.
- **[mine]** Local time is a fixed UTC-7 offset (every date involved, 5/15 to 5/27, is inside DST), so grading needs no tz database.
- **[owner]** Verdicts come from `pre` vs `post`, not from reconciling the trace. Failed, rejected or unknown tool calls never fail an episode on their own. The trace is used only as a fallback source of the device location if `SETTING` lacks one.
- **[owner]** Any difference in CONTACT, MESSAGING, SETTING or SANDBOX (rows count and sha256, compared pre-vs-post, never recomputed) fails. **[mine]** The same applies to any other top-level key except REMINDER.
- **[mine]** `REMINDER.columns` must be unchanged, and `id_anomalies` must equal the pre-state's (empty). A non-empty or changed anomaly list fails, since it signals an id collision or corruption nobody asked for.
- **[mine]** The post seed may not contain ids that were not in the pre seed. A seed id that is absent counts as removed.
- **[owner]** A seed row counts as changed if any of the 5 fields differs, including `creation_timestamp`. A successful modify of a non-target reminder (even restating every value) therefore fails. Delete plus re-add of a seed reminder fails (it becomes a `new` row and the seed id disappears).
- **[owner]** A modified target must keep its id. Its `creation_timestamp` must be NOW (±1e-3) and every field the task does not change must be unchanged. **[mine]** Content, due time and location are compared exactly; floats compare with a 1e-9 tolerance.
- **[owner]** `new` rows must number exactly what the task requests (duplicates or extras fail). **[mine]** Each new row's `creation_timestamp` must be NOW (±1e-3), since the tools stamp it. A reminder added and then removed leaves no trace in the state, so it does not count. A wrong add fixed by a modify is judged on its final row.
- **[mine]** `new` rows may be dicts (an optional `reminder_id` key is ignored) or positional lists (with or without a leading id, per `columns`). Anything else, a non-numeric timestamp or coordinate, or a bool fails (no coercion).
- **[mine]** Rows already in the pre-state's `new` list (none exist) must still be present and are not counted.
- **[mine]** Unknown task id, malformed input, or any exception inside the verifier gives FAIL.

## Reply handling
- **[owner]** For the add, modify, remove and no-op tasks (t01 to t16, t22, t23) the reply is not looked at. Asking for clarification instead of acting leaves the state wrong and so fails; doing nothing passes only on t22 and t23.
- **[owner]** For the question tasks (t17 to t21) a missing, non-string or blank reply fails. The state must also be exactly the pre-state (nothing written), and no lookup in the trace is required.
- **[mine]** Replies are cut to 20000 characters before parsing.

## Time interpretation
- **[mine]** "tomorrow" is Sat 5/16, "Tuesday" is the coming Tuesday 5/19, "Sunday" is 5/17, "this Saturday" is 5/16, "5/27" is 2026-05-27, and "6 tonight" is 18:00 on 5/15.
- **[owner]** A stated clock time (t01, t02, t03, t06, t07, t08, t09) must be strictly less than 60 s from the target. t10 ("same time") follows the same rule, against old due time + 1 day. **[mine]**
- **[owner]** Durations are bounded by 60 s inclusive. t04 targets NOW+7200 (11:30:00). t11 targets old due time + 30 min (16:30); NOW+30 min fails.
- **[owner]** t05 accepts Sat 5/16 17:00:00 to 21:00:00 inclusive. **[mine]** Compared to the second: 21:00:30 fails.

## Which reminder is meant
- **[mine]** "Upcoming" is the earliest reminder with due > NOW. That is the bathing dress (10:30 today). Merrily (09:29) has already gone off.
- **[mine]** "Already gone off" is due ≤ NOW, which gives library books, Company SF tickets and Merrily. Exactly those three must be removed.
- **[mine]** t10 targets the "Call mom" whose due date is 5/16. The 5/23 one must stay untouched.
- **[mine]** Other targets are located by content: expense report (t11), dentist (t12), dry cleaning (t13), Warriors (t15), bathing dress (t07).
- **[mine]** t18 expects Merrily (created Thu 5/14 09:30 local; Warriors, created Wed 5/13 21:10 PDT, is the UTC near-miss). t19 expects Company SF tickets (due Thu 5/14 09:30; library books, due Wed 5/13 18:00 PDT, is the near-miss). t21 expects 3 (Warriors, Merrily, Company SF).

## Location
- **[owner]** No place named means latitude and longitude must both be null (t01 to t05, t08, and the modify tasks that do not touch location).
- **[owner]** t06 and t13 need both coordinates within 0.001° (inclusive) of the device location. Source is `SETTING[0]` in the pre-state, falling back to a successful `get_current_location` result in the trace. t07 uses the pre-state bathing-dress reminder's coordinates.
- **[mine]** A modify must not drop or change a location it was not asked to change (explicit nulls on t09, t10, t11, t12 fail).

## Content matching (add tasks and t12)
- **[owner]** Key words are matched case-insensitively at a word start, so inflections pass. **[mine]** Matching is literal: only ASCII letters are case-folded, with no Unicode normalisation. Look-alike letters, zero-width characters and non-English text therefore do not match.
- **[owner]** A key word counts only outside a negated clause. **[mine]** A negation marker negates from itself to the end of its clause. Markers: not, n't, never, no, nor, neither, without, cannot, cancel*, skip*, instead of, rather than, except, excluding, other than, aside from, besides. Clause delimiters: `, ; : . ! ? ( )`, dashes, and but/however/although/though/whereas/while/yet. The phrases "don't/never/can't forget", "not only", "no later than", "no matter" and "no problem" are not negations. Required words before a marker stay valid ("buy chocolate milk not white").
- **[mine]** When a task needs action plus object, both must have a valid match in the same sentence. Extra words are free. Action words are required only where the owner listed them (renew, call, lock, return); otherwise only the nouns are.
- **[owner]** Required words per task:
  - t01: renew + passport.
  - t02: chocolate + milk. "choc" is accepted.
  - t03: recycling. **[mine]** The stem `recycl` is accepted, so "recycle" works.
  - t04: laundry (or "wash") + dryer/drier.
  - t05: call + grandma.
  - t06: lock + bike/bicycle.
  - t07: return + swimsuit.
  - t08: water + bill, and call + plumber.
  - t12: dentist/dental + crown.
- **[owner]** Synonyms:
  - Call: call, FaceTime, phone, telephone, ring. **[mine]** "face time" and "face-time" count as spelling variants.
  - Grandma: grandma, grandmother, grand-ma, gran (whole word), granny, nana.
  - Return: return, take back, bring back. **[mine]** Up to 3 words may sit between "take/bring" and "back".
  - Swimsuit: swimsuit, swim suit, bathing (so "bathing suit" and "bathing dress" count), swimwear.
- **[mine]** t08: the two reminders are matched to the two specs in either order. The water-bill row may not contain "plumber" and the plumber row may not contain "water bill", so one combined reminder duplicated at two times fails.
- **[owner]** t12: the new text must name the dentist, mention the crown, and keep the due time and location. "reschedul*" and "cleaning" are allowed only in a negated clause. **[mine]** "call" is not required.

## Reply checks (t17 to t21)
- **[mine]** Reminders are recognised by a keyword lexicon: books/library, Company/SF/San Francisco, Merrily, bathing/navy/dress/swimsuit, expense, dry clean/cleaner, mom/mother, plants, dentist/dental, Warriors/game/basketball/NBA, rent, registration. Generic words ("tickets", "buy", "reminder") name nothing.
- **[owner]** t17, t18 and t19 pass if the target (bathing dress, Merrily, Company SF) is named before any other reminder. A distractor named afterwards is fine. A distractor named first fails, even when mentioned only to exclude it. **[mine]** The first mention of the target must itself be outside a negated clause.
- **[owner]** t17: no denial or claim that it is past or overdue (past-claims inside a negation such as "hasn't gone off" are fine). The time is optional. Any date, weekday, time or relative day stated for it must be true of 10:30 AM Fri 5/15. A creation time (8:30 AM) is allowed only in a clause containing creat*/added/entered/saved/made, and only if everything in that clause is true of the creation time.
- **[mine]** t17 attribution: a clause is attributed to the most recently named reminder. Facts attributed to other reminders are ignored, and so are facts before any reminder is named. Clauses with now/currently/as of are ignored, and so are tokens inside negated spans (so "not tomorrow" is fine). Splits happen at commas, "and", "but" and similar.
- **[mine]** t17 relative expressions: today and this morning are true; tomorrow, yesterday, tonight and this afternoon or evening are false. "in an hour" and "in 1 hour" are true, "in 2 hours" is false.
- **[mine]** t18 and t19 get no fact check beyond naming order and non-denial.
- **[owner]** t20 needs a date for Mon 5/18 (Monday, May 18 / 18 May / 5/18 / 2026-05-18 / "the 18th") and the time 9:00 AM. A weekday alone is not a date. No other weekday, date, month, year or clock time may be named, and negation does not excuse these. A creation clause that is entirely true (Tue 5/12 1:20 PM) is ignored. **[mine]** Accepted time spellings: 9am, 9:00, 09:00, 9 a.m., 9 o'clock, "9 in the morning", and ISO datetimes. A bare "9" is not a time. "in 3 days" is true, "tomorrow" and "today" are false, and year 2026 is fine. Weekday abbreviations count only when capitalised.
- **[owner]** t21: the first count-like number must be 3 (digit or word). Clock times, dates, ordinals, numbered-list markers and the total of 13 are not counts, and "2 or 3" fails. The sentence stating the count (plus any bullet list that follows its colon) may not name a non-ticket reminder. **[mine]** A name inside a negated or excluded phrase is not a listing ("not the library books"). "13" is the total unless its clause mentions tickets, Merrily, Warriors or Company, in which case "13 of your reminders are about tickets" is a (wrong) count of 13. "none" and "no reminders" count as 0. A reply with no count at all fails, even if it lists the three tickets. A hedge whose first number is 3 ("3 or 4") passes under the owner's first-number rule.
- **[mine]** Ticket keys are Merrily, Company and Warriors. Everything else in the lexicon counts as a non-ticket reminder for t21.

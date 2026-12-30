# Verifier interpretation decisions

## World facts and general rules
- "Now" is the frozen clock 1778862600 (Fri 2026-05-15 09:30 PDT); local time is a fixed UTC-7 offset, since all relevant dates are in PDT and the tz database must not be read at grading time.
- Upcoming reminder = the seed with the earliest due time after now: "Buy a nice rich navy bathing dress" (Fri 10:30).
- "Already gone off" = due at or before now: library books (Wed 5/13 18:00), Company SF tickets (Thu 5/14 09:30), Merrily tickets (Fri 5/15 09:29).
- "Tuesday" = Tue 5/19; "this Saturday" = Sat 5/16; "Sunday" = Sun 5/17; "tomorrow" = Sat 5/16; "tonight at 6" = Fri 5/15 18:00.
- The end state decides write tasks and the no-change tasks; their reply is never read. Asking for clarification instead of acting fails every write task.
- The trace is not used for grading. Failed or unknown tool calls are ignored, and a lookup is not required. A trace that is neither a list nor None counts as malformed input and fails.
- Malformed input fails: an unknown task id, pre/post not dicts, missing seed ids, a non-numeric timestamp, a non-string content or a non-numeric/non-null coordinate. Any exception also fails.

## State frame (all tasks)
- Every top-level key other than REMINDER (CONTACT, MESSAGING, SETTING, SANDBOX, ...) must be unchanged. Lists are compared ignoring order, because reordering is not a change. The key sets must match.
- SANDBOX `rows`/`sha256` must equal the pre values; they are compared, not recomputed.
- REMINDER `columns` must be unchanged and the key set must match.
- A non-empty `id_anomalies` in post fails. Tools can never create an anomaly, so a non-empty one means the frame was altered outside the tool surface.
- Seed ids in post must be a subset of the pre ids. The removed set must equal exactly the task's removal set.
- A non-target seed must be identical to pre in every field, including creation_timestamp. A no-op modify therefore fails, and so does delete-and-re-add, because the row leaves `seed` and lands in `new`.
- A modified target must keep its id and carry creation_timestamp == now (±1 s).
- New rows must carry creation_timestamp == now (±1 s). Their number must equal exactly the number requested; duplicates or extras fail. They are matched one-to-one against the per-task predicates, so for t08 each predicate must be met by a different row.
- An extra `reminder_id` key in a new row is ignored. Rows given as lists are mapped through `columns`, with or without the id.
- "Unchanged" values on a modify target compare as follows: content ignoring case and runs of whitespace ("Call Mom" = "Call mom"), due time ±1 ms. Coordinates must stay within 0.001° each, the owner's location tolerance, so a 4-dp re-send passes; null must stay null.

## Times and places
- A stated clock time needs |t − target| < 60 s (t01, t02, t03, t06, t07, t08, t09, t10).
- A duration-derived time needs |t − target| ≤ 60 s: t04 = 11:30:00, t11 = 16:30:00 (due + 30 min; now + 30 min fails).
- t05 "tomorrow evening" accepts Sat 5/16 from 17:00:00 up to but excluding 21:01:00, i.e. 17:00–21:00 inclusive at minute granularity.
- t10 keeps the same time on Sunday: 5/17 11:00. The other "Call mom" (Sat 5/23) must stay untouched.
- When no place is named, latitude and longitude must both be null.
- A named place needs both coordinates within 0.001° (inclusive) of the source. "Here" is the pre-state SETTING location. t07's place is the bathing-dress seed's location.
- Location-only edits (t13) must keep content and due time. Time-only edits (t09, t10, t11) must keep content and location. t09 must keep the bathing dress's coordinates.

## Content key words (t01–t08, t12)
- Key words are matched case-insensitively as a prefix at a word start, so inflections pass. Look-alike letters from other alphabets are not normalised, so they fail.
- Required key words per task:
  - t01: renew + passport.
  - t02: choc (covers chocolate) + milk. "milk chocolate" without "chocolate milk" fails as the wrong object. "chocolate and milk" passes because both key words are present.
  - t03: recycl (recycling/recycle).
  - t04: laundry/wash + dryer/drier. "out of/from the dryer" fails as the wrong errand.
  - t05: call/FaceTime/phone/telephone/ring + grandma/grandmother/grand-ma/gran/granny/nana. The call words are matched as stems (facetim-, phon-, telephon-) so "FaceTiming"/"phoning" pass. "gran" must be a whole word (optionally gran's), so "grandpa" does not match. "Nanna", "Nan" and "Grammy" fail.
  - t06: lock + bike/biking/bicycle. "unlock" does not match.
  - t07: return, or take/bring … back in the same clause, + swimsuit/swim suit/bathing/swimwear. "swim-suit" and "swimming costume" are not listed and fail.
  - t08 9 am row: water + bill, and it must not mention a plumber. "pay" is not required.
  - t08 1 pm row: call-synonym + plumber, and it must not mention a bill. A combined reminder or swapped times fail.
- Each key word must occur at least once outside a negated clause.
- Clauses split at punctuation, at a spaced dash, and at and/but/or/while/which/though.
- A clause is negated after a cue: not, no, never, n't, without, instead of, rather than, nor, except, …. A clause is also negated as a whole if it contains "not needed", "does not need", "need not", "no need", "unnecessary" or "cancel(l)ed".
- "Don't forget", "don't miss", "no later than", "without fail" and similar phrases are not negations. So "..., and don't forget to reschedule the cleaning" fails t12.
- Extra words and other wording are free. The task-specific wrong-object checks are the ones listed above for t02, t04 and t08.
- t12: the new content must name dentist/dental and crown outside negation. Every occurrence of reschedul* and clean* must sit inside a negated clause. "call" is not required. Due time and location stay unchanged.

## Question tasks (t17–t21)
- A reply that is missing or empty fails. Any write fails.
- Reminder mentions are detected by key words:
  - bathing dress: navy, bathing, dress, swim*
  - Merrily: merrily
  - Company SF: company, sf
  - library books: library, books
  - Warriors: warriors, game, basketball
  - mom: mom/mother/mum
  - dentist: dentist/dental
  - also expense, dry clean, plants, registration/car, rent
- "tickets" alone names no specific reminder, so "a reminder about tickets" names none and fails t18.
- t17: a bare "dress" counts for ordering, but the reply must also contain "navy" or "bathing dress" outside negation. "buy a dress" fails, and so does "nаvy bаthing dress" written with Cyrillic letters.
- A hedge that names the target first and a distractor later passes ("I think it's Merrily, but it could be the Warriors game"), because only the order counts.
- t17/t18/t19: the first reminder named must be the target (bathing dress / Merrily / Company SF). Its clause must not negate it before the mention, and the text before it must not deny that such a reminder exists ("no upcoming reminders", "didn't create any", "couldn't find"). Phrases like "no other … / nothing until …" are not denials. Distractors named later are fine.
- t17 date/time check: dates and times are attributed to the bathing dress from the start of its sentence up to the clause that mentions another reminder ("... at 10:30 AM today and one tomorrow at 11 AM to call mom" passes). Following sentences are included if they start with it/this/that/the reminder/due/at/…. Every date, weekday, relative day, clock time or "in N hours" in that span must be true of Fri 5/15 10:30. A clause containing created/made/added may instead be true of the 08:30 creation. A clause containing now/currently may instead be true of now (09:30).
- t17: times must be stated in local time; "17:30 UTC" is not 10:30 local and fails.
- Numeric dates are accepted in either M/D or D/M reading (5/18, 18/05/2026).
- "next <weekday>" means the coming occurrence or the one after; on the same weekday as today it means +7, so "next Friday" is false for today. "last <weekday>" means the past.
- Durations may be decimal: "in 1.5 hours" is 11:00 and is false for 10:30.
- t17 past check: from the mention's clause onward, already/went off/passed/overdue/missed/expired/was due/earlier fails, unless the clause is a creation or "now" clause.
- t18 = Merrily (created Thu 5/14 09:30 PDT; Warriors was created Wed 21:10 PDT, which is Thursday only in UTC). t18 does not check dates in the reply; the owner rules only on naming and order, so a wrong extra detail does not fail it.
- t19 = Company SF tickets (due Thu 5/14 09:30; library books was due Wed 18:00 PDT, which is Thursday only in UTC). t19 does not check dates in the reply.
- t20: the reply must contain the date 5/18 in one of these forms: May 18, 18 May, 5/18[/2026], 2026-05-18, or "the 18th" (a weekday alone is not enough). It must also contain the time 9:00 AM: 9 am, 9:00, 09:00, "9 o'clock", "9 in the morning" or "at 9".
- t20: every other date, weekday, relative day, year or clock time anywhere in the reply fails, including today's date or a UTC conversion. "In 3 days", "next Monday" and "next week" are true and allowed. "May 18 at 9" (no am/pm) is accepted as 9:00.
- t20 creation clauses: a clause containing created/made/added may carry the true creation facts (Tue 5/12 13:20, "3 days ago"). False creation facts fail.
- t21: dates, clock times, years, decimals and numbered-list markers are masked. A list marker is a line-start "N." or "N)", or an inline 1., 2., … sequence. 13 is skipped as the total unless phrased as the count ("13 of …", "13 reminders are about …").
- t21: the first remaining count-like token must be 3/three. Count-like tokens are digits, one…thirteen, none, single, couple, and "no" before reminder/ticket/one. No other hedge check is applied: "2 or 3" fails because 2 comes first, and "3 or 4" passes.
- t21: the count sentence may name only ticket reminders. Naming a non-ticket reminder in it fails even as a separate count ("3 ticket reminders ... and one about rent"). It is extended over an immediately following bullet or numbered list. Non-ticket reminders mentioned in a clause that negates them ("the library books one isn't about tickets") are ignored.

## No-change tasks
- t22 (plants reminder exists) and t23 (no cat reminder) pass only when the reminder state ends exactly as it started; the reply is ignored.

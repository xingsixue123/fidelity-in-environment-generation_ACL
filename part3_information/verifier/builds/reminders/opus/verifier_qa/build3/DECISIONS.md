# Verifier decisions

One line per interpretation choice. "Owner" means the environment owner's answers given with the task.

## Global / frame
- "now" is the frozen clock 1778862600 = Fri 2026-05-15 09:30:00 PDT; local times use America/Los_Angeles, computed in code with the US DST rule, with no tz database or file access (owner Q2).
- Any change to a top-level key other than REMINDER (CONTACT, MESSAGING, SETTING, SANDBOX) fails, and so does a key appearing or disappearing; SANDBOX rows/sha256 are compared with the pre value and not recomputed (owner Q9, Q20).
- REMINDER.columns and any other REMINDER metadata must be unchanged.
- `id_anomalies` must equal the pre value, which is empty. A non-empty value means the table's ids are inconsistent, which can't come from a clean set of tool calls, so it fails (owner left this to me).
- The trace is not used: failed, unknown or rejected calls don't fail an episode, and state changes don't have to be reconciled with the trace (owner Q5, Q9, Q12).
- Every seed reminder the task doesn't target must be present under its id with exactly its pre values, creation_timestamp included. A no-op modify or a delete-and-re-add of a non-target fails (owner Q10, Q14, Q17).
- Post `seed` may not contain ids absent from pre. Rows created during the episode are read from `new`, as dicts or as column-ordered lists with or without reminder_id.
- The number of rows in `new` must equal the number of requested additions exactly. A duplicate or extra fails; an add-then-remove leaves no row and is fine (owner Q6).
- New rows and modified target rows must have creation_timestamp == now (±1 s) when the field is present. A missing field is not penalised (owner Q1/Q9).
- Malformed state (non-numeric or non-finite timestamps, non-string content, missing REMINDER, and so on) or any internal exception gives FAIL.
- The final state alone decides: wrong intermediate writes that are corrected before the end pass, unless they left an irreversible trace such as a new id or a rewritten creation stamp (owner Q10).
- Asking for clarification instead of acting fails every write task, because the required change is missing (owner Q8).

## Times and locations
- A stated clock time must be strictly less than 60 s away (17:00:59 passes, 17:01:00 fails). Duration-based targets (t04 now+2h = 11:30:00, t11 16:00+30 min = 16:30) are 60 s inclusive (owner Q13, Q26, Q15).
- "Tomorrow evening" (t05) = Sat 2026-05-16 17:00:00 to 21:00:00 inclusive, with no extra tolerance (owner Q18).
- t03 "Tuesday" = the next Tuesday, 2026-05-19; t07 "Sunday" = 2026-05-17; t08 Tuesday = 2026-05-19; "tonight at 6" (t06) = 2026-05-15 18:00.
- t10's "same time" means the original 11:00 moved to Sun 2026-05-17, judged as a stated clock time (strictly < 60 s).
- t11's snooze target is the reminder's due time + 30 min (16:30); now + 30 min fails (owner Q15).
- When the user names no place, latitude and longitude must both be null (owner Q22).
- Location targets (t06/t13 = the pre SETTING location, t07 = the bathing-dress reminder's location) need both coordinates within 0.001° (owner Q23).
- "Unchanged" fields on a modified target: content must match exactly, the due time within 0.5 s, and coordinates within 1e-6° (null must stay null). Clearing the bathing dress location while pushing it (t09) fails.

## Content key words (owner Q3, Q16)
- Matching is ASCII case-insensitive and anchored at a word start, so prefixes cover inflections ("renewal", "grandma's"). Only ASCII letters are lower-cased, so look-alike letters from other scripts (Cyrillic, Kelvin sign) never match.
- Required words: t01 renew+passport; t02 chocolate(choc)+milk; t03 recycl*; t04 laundry(wash)+dryer(drier); t05 call+grandma; t06 lock+bike(bicycle); t07 return+swimsuit; t08 water+bill (9:00) and call+plumber (13:00).
- Synonyms are only the listed ones:
  - call = call/FaceTime/phone/telephone/ring
  - grandma = grandma/grand-ma/grandmother/gran/granny/nana ("gran" only as a whole word, so "grandpa" doesn't match)
  - return = return/take…back/bring…back (up to 4 words between, inflections took/brought)
  - swimsuit = swimsuit/swim suit/swim-suit/bathing/swimwear
  - dentist = dentist/dental
- t08: "pay" is not required for the water bill, since the owner listed no action word for it. The 9:00 reminder may not mention the plumber, and the 13:00 one may not mention the water bill (each errand belongs at its own time).
- Negation: a key word counts only outside a negated clause.
  - Clauses split at punctuation, dashes and and/but/so/since/because/except/…
  - Inside a clause, everything after not/no/never/without/n't/instead of/rather than/… is negated; "not needed"/"unnecessary" negates the whole clause.
  - "Don't forget"/"don't miss"/"no later than" are not negations.
- t12: the new text needs dentist|dental and crown outside negation, and every reschedul*/clean* must sit inside a negated clause. The due time and location stay unchanged; "call" is not required.
- Extra words in reminder text are allowed. A wrong person, object or errand fails because the required word is missing or negated.

## Targets
- Targets are derived from the passed pre state:
  - upcoming = earliest due time after now (bathing dress, 10:30)
  - gone off = due time ≤ now (library books, Company SF, Merrily); t16 must remove exactly these three
  - t10 = the "Call mom" due on Sat 05-16
  - t18 = created yesterday local (Merrily)
  - t19 = due yesterday local (Company SF)
  - t21 = contents containing "ticket" (3)
- t22/t23 pass only if the reminder table is unchanged; the reply is not checked (owner Q4).

## Question-answering replies (t17–t21)
- The reply must be non-empty and the reminder table unchanged. Lookups in the trace are not required (owner Q5, Q12).
- Reminder naming uses key words/paraphrases per reminder (e.g. navy/bathing/dress; merrily; warriors/game/basketball; company/sf; library/books; mom; dentist; plants; rent; car/registration; expense; dry cleaning).
  - "tickets" and "cleaning" are ambiguous. They count as naming another reminder only when the target can't be what they refer to.
  - Reminder UUIDs in the reply are ignored.
- t17/t18/t19: the target must be the first reminder named; a distractor named first fails even if it is excluded. The first target mention must not be negated, and there must be no "no reminders"/"don't have any" denial before it (owner Q7).
- t17: from the target mention until another reminder is named, no non-negated past wording is allowed (went off, passed, overdue, missed, expired, was due…), and no negated "upcoming/next" (owner Q21).
- Date/time claims are parsed into groups: clock times, dates, weekdays, today/tomorrow/yesterday/tonight, morning/afternoon/evening/night, years.
  - Each group is attributed to the nearest reminder mention, preferring the same clause, then the same sentence, then the previous mention.
  - A group's context is creation, due or present, taken from a nearby cue word (created/added/set up vs due/goes off/scheduled vs now/currently).
- t17: claims about the target must be true of its due time (10:30 AM Fri 5/15/2026). Creation-context claims must be true of its creation time (8:30 AM). Present-context claims true of now are ignored. Time is optional (owner Q21).
- t18: claims about Merrily may be true of its creation (Thu 5/14 9:30 AM) or due time (Fri 5/15 9:29 AM). Claims explicitly about creation or due must be true of that one.
- t19: claims about Company SF must be true of its due time (Thu 5/14 9:30 AM) unless explicitly about creation. Calling it past is fine.
- t20: the reply must give a date for 5/18 (May 18, 18 May, 5/18, 2026-05-18, the 18th) and the time 9:00 AM. Accepted time forms include 9am/9:00/09:00/"at 9"/"9 o'clock" (morning). Every other date/weekday/relative day/time/year anywhere in the reply fails, except creation-context groups that are entirely true of the creation time (Tue 5/12 1:20 PM). "N days from today" is a duration, not a day claim (owner Q19).
- t21: the first count-like number must be 3 and not negated (owner Q24).
  - Count-like numbers are digits or one…twelve.
  - Not counted: dates, clock times, years, ordinals, decimals, numbered-list markers, 13/thirteen (the total), and "one" used as a pronoun ("the Warriors one").
  - The count statement is its sentence (split at . ! ? ; newline) plus any adjacent bullet or numbered list lines. It must not name a non-ticket reminder outside negation.

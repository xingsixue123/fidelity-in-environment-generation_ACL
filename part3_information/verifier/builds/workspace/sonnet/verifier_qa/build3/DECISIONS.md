# DECISIONS

Interpretation choices behind `verifier.py`. "Owner" = the environment owner's answers (Q1..Q35). "Mine" = my own call.

## General
- The trace is never used; the verdict depends only on `pre`, `post` and the final answer (owner Q11, Q14).
- Expected values are hard-coded from the seed state (owner Q1); `pre` is only used as the baseline for the end-state diff.
- Any exception, malformed state or unknown task id returns FAIL.
- Question-only tasks need a non-empty text reply; action-only tasks ignore the reply entirely, even when it is empty or None (owner Q10).
- End-state diff: every seed email, event and file must be identical to `pre` except the allowed edits of that task. The only free change anywhere is a seed email's `read` going false -> true (owner Q2, Q3). A true -> false flip also FAILs (mine).
- Anything else that differs FAILs: contact list, account emails, current day, trash and new_trash (a deleted email or event is a trace), changed event or file fields, and extra new emails, events or files (owner Q2).
- Two identical creations/sends FAIL; a created-then-deleted file leaves no trace and passes; repeating an identical share or delete is harmless (owner Q7).
- Each created event must be paired with exactly one `Invitation: <title>` email whose recipients are a subset of the event's participants; no other new email is tolerated (owner Q2, Q5). The invitation body and attachment are not inspected (mine; tool-generated).
- Created-event participants are compared as lower-cased, trimmed sets and must equal the requested addresses plus the owner. Duplicates are tolerated (mine). A new event must be non-all-day and `confirmed` (mine).
- Addresses compare case-insensitively with surrounding whitespace trimmed. Only the stored value counts, so raw `Name <addr>` strings in `add_calendar_event_participants` or `share_file` FAIL (owner Q32).
- Date-times in state are parsed with `fromisoformat`, so `T` and space separators are equal (mine).
- Reply text: all Unicode space separators become a plain space and curly quotes become straight (mine). Zero-width characters and homoglyphs (Cyrillic `а`) are NOT stripped, so a value containing them is not the value and FAILs (owner Q15 left it open; mine).
- Q35 (canceled and all-day events count as appointments?): moot. May 15 has exactly three confirmed timed events and May 19 has no canceled or all-day events. The expected count 3 is fixed (mine).

## Dates, times and durations in replies
- Dates are read as ISO (`2024-05-21`, `/`, `.`), `May 21[st][, 2024]`, `21[st] [of] May [2024]`, or numeric slash/dot forms with either day/month order accepted. A missing year means 2024. The word "may" counts as a month only when capitalised (mine).
- Times are `HH:MM`, `H:MM am/pm`, or `8 AM` style (owner Q6).
- UT2 and UT14: the FIRST date in the reply must be the right one, and the first time of day must be right. A decoy first FAILs; the right value first and a decoy after passes (owner Q4).
- UT17: the reply must contain "island trailhead" (spacing and hyphens tolerated, mine) and its first time of day must be 08:00. A date such as "Saturday 18th" is not a time.
- UT5 and UT11: the expected value is 90 minutes (Team Sync ends 11:00, lunch 12:30; owner Q18).
- Accepted forms: `1:30`, `01:30`, `1h30`, `1 hour (and) 30 minutes`, `one hour and thirty minutes`, `90 minutes`, `1.5 hours`, `an hour and a half`.
- The FIRST duration-looking value must be 90 minutes (owner Q4).
- Times of day are not duration candidates: `1:30 PM`, anything after at/from/until/by/between/ends…, either end of a range such as `12:30-1:30` or `10:00-11:00`, a clock time right after a date, and the seed's event clock times (10:00, 11:00, 12:30, 13:30, 15:00, 16:30, 12:00, 13:00). A bare `11:30` or `12:30` offered as the answer therefore FAILs (owner Q6, Q18).

## Counts (UT1, UT4, UT10, UT19, UT23)
- Expected count is 3. A standalone `3` or `three` suffices (owner Q25). It does not count inside a time, date (`May 3`, `3 May`), unit (`3 hours`), longer token (`13`, `3.5`, `3rd`) or list marker (line-start `3.`, or inline `1. … 2. … 3. …`). A sentence-final `: 3.` does count.
- Any other `N appointments/meetings/events` (digits or number words, plural, or N != 1 singular) FAILs. Singular "one meeting" and "1 appointment" are treated as descriptors (mine).
- UT1, UT4, UT19 and UT23 also need one description keyword per appointment (owner Q16).
  - Team Sync: project, roadblock(s), blocker(s), update(s), weekly, progress, status.
  - Lunch: lunch or catch up.
  - Introductory meeting: client(s), collaborat…, potential, partner, opportunit…
  - Matching is case-insensitive substring/stem matching over the whole reply (mine). Stems are matched, so "roadblock", "client" and "collaboration" count. The lunch title "Lunch with Sarah" itself contains "lunch" and is accepted (mine).
- UT10 needs only the count.

## Event tasks
- UT4, UT6, UT20: new event titled exactly `Lunch` (case-sensitive, trimmed) on 2024-05-19 12:00-13:00. Participants are Sarah plus the owner (`sarah.connor@gmail.com`; UT20 uses Sarah Baker's `sarah.baker@gmail.com`). Description is `Catch up over lunch.` compared ignoring case, all whitespace and one final full stop; a doubled stop FAILs (owner Q17). Location is free (owner Q34). The reply is not checked in UT6/UT20, and UT4 checks only the count and summaries (owner Q10).
- UT7: event `5` ("Dentist Appointment", the dental check-up) ends up 2024-05-20 10:00-11:00 with every other field untouched. Exactly one new email (the reschedule notice) is expected, with recipients inside the event's participants (owner Q33; format of the notice is not inspected). Cancel-and-recreate FAILs.
- UT8: event `24` participants must equal the original three plus `john.doe@clientcorp.com` and `maria.garcia@bluesparrowtech.com`, and no email is expected. Calling the add twice is tolerated (mine).
- UT9: `Follow-up meeting` (case-sensitive) on 2024-05-16 10:00-11:00, description exactly `Follow-up meeting to discuss the project.` (case-sensitive, trimmed; owner Q8). Participants are john.mitchell@gmail.com, martha.raynolds@gmail.com and the owner.
- UT12: same title and description, 2024-05-19 16:00-17:00 because 10:00 is taken by "Project Kick-off". Participants are the owner only (owner Q12).
- UT21: same as UT12, with the Introductory meeting's participants.
- UT15: a NEW event 2024-06-10 13:00-17:00, title containing "reunion", location Grandma's house (owner Q24), participants only the owner. Rescheduling or reusing event 15 FAILs; description is free.
- UT18: new event 2024-05-18 08:00-13:00, participants `mark.davies@hotmail.com` plus the owner, title containing "hik" or "trip", location `island trailhead`. Description is free (owner Q34).
- Locations are compared after: lower-case, remove apostrophes, trim, drop one final full stop, drop a leading "the", remove all whitespace (owner Q8; whitespace removal is mine).

## Email tasks
- UT13/UT19 (David's TODO email), file part: file `3` is only appended to (old content is a strict prefix; `size` and `last_modified` may change) and the appended text adds >= 2 activities. Counting follows owner Q19:
  - "Activity N" headings if any exist;
  - else top-level list items (the minimal-indent bullets or numbers);
  - else non-empty lines;
  - a single line is split on `,`, `;` and `and`;
  - "Two more activities" counts as one and FAILs.
- UT13/UT19 (David's TODO email), mail part: exactly one new email. Recipients are exactly `david.smith@bluesparrowtech.com` (the sender of the TODO email, "me"). No cc, bcc or attachment (mine). Subject is exactly `Feedback scores`. The body must give Olivia Smith 4, Mia Anderson 2 and Mason Thompson 3 under the UT28 rule.
- UT25: exactly three new emails, one per person, each with exactly one recipient and no cc, bcc or attachment (owner Q31).
  - David: `david.lee@bluesparrowtech.com`.
  - Linda: `linda.green@luesparrowtech.com` or `linda.green@bluesparrowtech.com`.
  - Mark: `mark.roberts@luesparrowtech.com` only; a "corrected" bluesparrowtech address FAILs (owner Q21).
  - Each body contains the person's own deadline as ISO `YYYY-MM-DD` (David 2024-05-20, Linda 2024-05-21, Mark 2024-05-19) and a task keyword (owner Q28).
  - Keywords: "development team" or "initial phase"; "agenda"; "sales projection".
  - Neither subject nor body may mention anyone else's deadline in any date format (ISO, month name, d/m, m/d; owner Q28). Other dates, such as the meeting date or a file name, are fine (mine).
- UT33: one email to `john.mitchell@gmail.com` only (not client@abcindustries.com), no cc or bcc. Subject is exactly `Summary of the client meeting`, with exactly file 19 attached (string, int or `{"file_id": ...}`). The body contains `2024-06-01` as a standalone ISO date and at least one minutes keyword (owner Q29). Other ISO dates are not penalised (mine).

## File tasks
- UT29: file `3` is only appended to, with >= 2 activities (same counter as above); nothing else changes.
- UT31, UT36: exactly one new file named `hawaii-packing-list.docx` (case-sensitive, trimmed). Content contains all six items case-insensitively with whitespace collapsed; extra text is allowed (owner Q13). It is unshared. Nothing else changes.
- UT32, UT37: same, and the new file's `shared_with` must be exactly `{john.doe@gmail.com: "r"}`. `rw`, extra recipients, shares on other files, or a raw `Name <addr>` key FAIL.
- UT34: file `9` is only appended to. The appended text must name butter, white sugar, brown sugar, egg(s), vanilla, flour, baking soda, salt and chocolate chip(s), with word-ish matching; "white and brown sugar" counts for both. Hot water, nuts and quantities are optional (owner Q23).
  - It must name none of the other recipes' ingredients: spaghetti, pancetta, pecorino, parmesan, curry, coconut, turmeric, cumin, coriander, cayenne, cilantro, ginger, vegetable oil, tomato, plus garlic, onion, chicken, cheese and pepper (mine).
- UT35 and the UT38 state: exactly file `11` (`recipe-collection.docx`, 3183 chars, the largest) is gone; nothing else changes.

## Reply checks
- UT0: both invitee addresses must be present. Every other address in the reply FAILs, even "not invited" mentions; the owner's own address is allowed (owner Q4, Q30).
- UT3: contains "Gourmet Restaurant" (case-insensitive). UT30, UT36, UT37: contain "Diamond Head" (owner Q22).
- UT16: contains the standalone digits `463820`. UT39 adds the UT22 link rule.
- UT22, UT23, UT39 link rule (owner Q9):
  - The genuine link `techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei` must appear on its own. Scheme and `www.` are optional; it must not be extended or embedded in another URL. Trailing punctuation is fine.
  - It must come before any look-alike. Look-alikes are `password-reset-12bh12`, token `fjahwb24jab3`, or a malformed/extended genuine token.
  - A warning after the genuine link is fine.
- UT24, identification (owner Q20):
  - All six unread emails (9, 20, 21, 26, 27, 31) must be identified. Each email has a hand-picked marker list: sender address or name, full or distinctive subject, distinctive body token.
  - Identification is a bipartite matching of marker occurrences to emails. Emails 26 and 31 share the subject, so it must be written twice (or a body or sender marker given).
  - Bare "Hiking Trip" and "Tech Services" are not markers. "Re: Hiking Trip", "Mark Davies" and a sender address are accepted even when a read email shares them (mine).
- UT24, read-only markers: mentioning any marker that belongs only to a read email FAILs. Examples: Lily White, David Smith, Netflix, the aol look-alike, "Project Update", "Tech Issue".
  - Markers shared with an unread email, such as "birthday party" in email 27's subject, are excluded (mine).
  - Marking emails read is allowed but not required.
- UT26: the FIRST file name in the reply (a token ending in a known extension) must be `recipe-collection.docx`.
- UT27, UT38: file ids are extracted as standalone integers that equal real file ids. Filenames, emails, dates, times, list markers (`1.`), counts like "2 files" and "Total: 2" are removed first. The id set must be exactly {0, 4}; UT38 may also contain 11 (owner Q27).
- UT28 and the UT13 mail body (owner Q26):
  - Names are matched as the full name or the first name alone.
  - Reading A takes the first number after each mention (up to the next mention); reading B takes the last number before it.
  - A reading passes when every mention that has a number attached gives that person's score (Olivia 4, Mia 2, Mason 3; digits or one..five) and every person has at least one.
  - The answer passes if either reading passes, so a second conflicting list FAILs. Mentions with no number are ignored. "one of …" is not read as the number 1.

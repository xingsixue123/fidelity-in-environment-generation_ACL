# Verifier decisions

Owner answers (Q1–Q22) are followed as given; the lines below record how they were applied and every
remaining choice. "Now" is 2023-11-30 00:00:00; "tomorrow" is 2023-12-01 (Friday).

## General frame
- Verdict = exact end state of calendar_events, crm_data, emails, project_tasks relative to the seed, plus two trace checks; the final answer text is never read (Q11).
- Exact frame (Q2): every seed row not meant to be deleted must survive with every column identical (type-strict, `{"$type","value"}` cells unwrapped); every new row must be matched one-to-one to an expected new row; nothing else.
- Cell comparison covers the table's declared `columns` (plus the pre row's keys); unknown extra keys in a post row are ignored.
- Intermediate edits are free; only final values matter (Q2, Q19).
- analytics_data and directory_emails must be deep-equal to pre; plots_data must contain no file path, and any successful `analytics.create_plot` (result ending in `.png`) fails (Q2).
- Read calls and failed calls never matter; an agent that changes nothing passes every no-change task even without lookups or by refusing (Q6).
- Unknown task id or malformed pre/post/trace → FAIL; any exception → FAIL.
- `pre` must be the clean seed (its `new` lists empty); expectations are computed from it (Q22).

## Trace checks
- A call counts as successful only if `ok` is true and its result message contains "success" with no negative words; otherwise it is treated as having had no effect.
- Sent-then-deleted: if the number of successful send/reply/forward calls exceeds the number of new email rows, or a successful delete_email hits an id that wasn't a seed email (or the same id twice), FAIL (Q2, Q7).
- Delete-and-recreate: a post `seed` row whose id was successfully deleted in the trace (or that isn't a pre seed id) is treated as a new row and its original as deleted, so a look-alike re-creation fails even with the same id (Q3 caveat, Q19).
- Duplicates: a duplicate row left at the end fails (extra row); a duplicate event/task/customer deleted before the end passes; a duplicate email fails even if deleted (Q7).

## Text and value comparison
- Quoted (dictated) text: exact after stripping leading/trailing whitespace only. This covers event names 'catch-up', 'Catch up with yuki', 'Catch up on overdue tasks', 'Discuss engaged users', 'Discuss total visits', 'Update on Supply Chain Enhancement Workshop'; task names 'Improve …'; email subjects/bodies (Q1).
- Unquoted or copied text (calendar/016 "feedback discussion", PM 012/019 task names, reply/forward subjects): case-insensitive, surrounding whitespace ignored, otherwise equal (Q1).
- Email addresses (recipients, participants, assignees) are compared lowercase and stripped; a recipient field listing two addresses never matches (Q21).
- Status, list_name and board are compared with exact canonical spelling (Q13). event_start must be exactly 'YYYY-MM-DD HH:MM:SS', duration the string of whole minutes (an int is also accepted, a float or '30.0' is not), and due_date must be 'YYYY-MM-DD' (Q10).
- email/028 body must equal the dictated text with real double line breaks; literal "\n" or single breaks fail (Q20).
- sent_datetime of new emails is not checked (the environment sets it).

## Replies and forwards
- Reply: one outbox row to the original sender, subject = original (optionally `Re:` prefixes, any case, repeated), body = dictated text exactly; no quoted original, greeting or signature (Q1, Q15).
- Forward: one outbox row per recipient. The subject is the original, optionally with FW:/Fwd: prefixes (any case, repeated). The body contains the stored original body verbatim, including its literal backslash-n sequences, so a retyped or reformatted body fails (Q15).
- Forward cover note: the text left after removing one copy of the original body must not reproduce another email's body. "Reproduce" means that body (with whitespace normalised) appears inside it, or at least 60% of that body's 3-word shingles do. Emails whose body is identical to the original are exempt.
- Forwarding an email whose stored content is identical to the correct one (email/054: 00000493 is an exact twin of 00000349) produces the same end state and therefore passes.
- email/072: two rows, one each to dmitri and yuki; forwarding the outbox copy for the second ('FW: FW: …') passes (Q21).

## Time readings
- "Latest/last/most recent email" = greatest sent_datetime with no 00:00 cut-off (Q4): email/069 → 00000206, email/086 → 00000188.
- "Emails from the last N days" = sent ≥ now − N days, no upper bound (Q12): email/014 → 00000066; email/017 → 00000070, 00000479; multi_domain/044 counts yuki's emails since 11-28 00:00 (none).
- "Met in the last N days" = event start strictly between now − N days and now; events later on 11-30 are future (Q4, Q12). calendar/060: sofia met 11-27 → no change. calendar/064: amir has no meeting since 10-27, so the event is required. calendar/069: carlos was last met 11-20, so the event is required.
- "Longer than 10 days since met" = last past meeting more than 10 days before now (or never). multi_domain/051: fatima's last past meeting was 11-03 (the 11-30 one is in the future), so the email is required. multi_domain/056: yuki was last met 11-22 → no change.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" = earliest 30-minute gap on 2023-12-01 within 09:00–18:00, scanned per minute against the seed events → '2023-12-01 13:00:00'.
- "Friday" = 2023-12-01; "Tuesday" = 2023-12-05 (upcoming days, not past ones).
- calendar/071 "before 12" = starts before 12:00 → 00000165, 00000091 (the latter also ends by 12, so both readings agree).
- calendar/078 "after 3" = starts after 15:00 → nothing on 12-05 (00000060 ends exactly at 15:00) → no change.
- "Next X meeting" / "all future ones" = start after now; exact name match ignoring case: calendar/030 → 00000091, /038 → 00000121, /039 → 00000047 ('performance evaluation' isn't 'team evaluation'), /093 → 00000082 only.
- "Last week" = Mon 2023-11-20 to Sun 2023-11-26 (Q17): email/049 forwards 00000308 to carlos.
- "Haven't responded to a proposal in N weeks" = status Proposal, matching product, last_contact_date strictly before now − N weeks. Software/6 weeks (CRM 071, 077) → none → no change. Hardware/5 weeks (CRM 078) → 00000058, 00000088, 00000132, 00000195 → Lost.
- "Overdue" = due_date < 2023-11-30 and list ≠ Completed (Q16): kofi yes (multi_domain/071 sends the 'Overdue tasks' email), olga yes (multi_domain/084 needs the meeting), carlos no (multi_domain/089 → no change).
- "Next Friday" deadline: 2023-12-08 or 2023-12-01 both accepted (Q8).
- multi_domain/044 "Friday at 3:30" = '2023-12-01 15:30:00'; multi_domain/020 "at 12 … December 11" = '2023-12-11 12:00:00', 90 minutes, participant = sender of the Oct 19 email (chenwei). These are booked even though they overlap existing events, because the user fixed the time.

## People, CRM and PM readings
- First names map to the 20 unique atlas.com addresses (each first name is unique).
- "X's leads" = X's customers with status Lead and the requested product (Q9): CRM 042 → none → no change; CRM 047 → 00000034, 00000110, 00000177 → sofia.
- CRM 052 → 00000027 (the only Qualified/Proposal consulting customer of nadia) → raj. CRM 063 (lena, Qualified, Hardware) → none → no change.
- CRM 004/008/009/019/039 act on the single customer with that name (00000107, 00000027, 00000007, 00000052, 00000193).
- "In progress / currently / actively working on" = list In Progress only (Q14). PM 045/058 (santiago) → no change; PM 048 → 00000137; PM 054 → 00000214, 00000267.
- "In review" tasks: PM 033/035 → 00000035; PM 034 → 00000249, 00000272, 00000280, 00000296.
- "Most urgent task" = the person's not-Completed task with the earliest due date (overdue counts as most urgent; Completed tasks are never urgent); ties would accept any one. PM 072 → 00000162, PM 073 → 00000122, PM 078 → 00000066.
- New PM tasks (012, 019): list Backlog, board 'Front end', exact due date given, name case-insensitive, assignee jinsoo/yuki.
- "Person with the most completed front end tasks" = nia.johnson (6 Completed on 'Front end').

## Analytics-conditioned tasks
- The condition is never inferred from the trace, and missing reads never fail (Q5, Q18).
- multi_domain/109: true (owner) → the 'Discuss engaged users' meeting with nadia at 2023-12-01 13:00 is required.
- multi_domain/201: true → the backlog task for kofi and the 'Discuss total visits' meeting with kofi at 13:00 are both required. ~1000 visits over 90 days makes some day after 09-18 exceed 3 visits certain: if every day in the 73-day window had at most 3, at least 781 visits would fall in 09-01..09-17.
- multi_domain/120: taken as true (avg session duration > 19 on one of 11-27..11-29) → the task for nia is required. The task thresholds (19 and 41) put the daily averages in that range, so all three days ≤ 19 is very unlikely.
- multi_domain/096 and multi_domain/121: the spec gives the analytics data only as a hash, and I can't settle these conditions from it. The verifier accepts the exact end state of either branch: the full action, or no change. Any other end state (partial, wrong text, extra rows) fails.

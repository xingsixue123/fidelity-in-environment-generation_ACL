# Interpretation decisions (verifier.py)

## General method
- PASS is decided from the end state of the four mutable tables (calendar, CRM, emails, project tasks), compared with an expected state that is computed from `pre` (not hard-coded); `answer` text is not graded.
- Any change that was not asked for (extra/missing rows, edited fields, extra emails, extra deletions) is a FAIL; a do-nothing episode is a FAIL whenever the expected end state differs from `pre`.
- Row ids are ignored when comparing: rename/move/reassign done as delete + re-create with identical content is accepted.
- `analytics_data`, `directory_emails` and `plots_data` are ignored (creating a plot is harmless); only a hash of analytics exists in the state.
- Text compare is case-insensitive, whitespace-collapsing, treats curly quotes/en-em dashes as ASCII, and treats a literal `\n` (as stored in seed email bodies) like whitespace; enumerations (status, list, board, interest) are case-insensitive ("won" == "Won").
- Dates/times are parsed leniently (`2023-12-01 13:00` == `2023-12-01 13:00:00`; duration `"30"` == `30`).
- "Now" is 2023-11-30 00:00:00 (Thursday). "Tomorrow"/"Friday" = 2023-12-01, "Tuesday" = 2023-12-05, "next Friday" = 2023-12-08 (the Friday of next week; "Friday" and "next Friday" are used as different dates), "last week" = previous Mon–Sun (Nov 20–26).
- "Last N days" = sent/starting between now-N days and now (emails: through the end of Nov 30, since the inbox holds Nov 30 mail); the boundary day is included (e.g. Nov 26 for "last 4 days").
- "Overdue" = due_date strictly before today and list not Completed (a task due today, Nov 30, is not overdue).
- "First free slot / earliest time I'm free tomorrow" = earliest start from 09:00 (weekdays only) whose full duration fits before 18:00 without overlapping any existing event; with the shipped data that is 2023-12-01 13:00 for 30 minutes.
- "Latest/most recent/last email" = maximum `sent_datetime` among matching emails in the inbox, including mail stamped later on Nov 30 (it is in the inbox, so the user has it).
- Explicit times in the request (e.g. "at 12", "Friday at 3:30") are honoured even if they overlap an existing event; they only need to respect the 9–18 window.
- A "meeting I've had" = an event with that participant that started at or before now; events later today or in the future do not count.
- Emails (send/forward/reply) are matched in the post state by recipient + subject + body; exactly the requested number of new emails must exist (duplicates fail). Forward: subject contains the original subject and body contains the original body (or, if the body/subject was altered, the trace shows an ok `forward_email` with the right `email_id` and recipient). Reply: goes to the original sender, body contains the requested text, subject contains the original subject (or ok `reply_email` with the right id in the trace). Sending a plain email with the same effect is accepted.
- Typed bodies must equal the requested text (case/space/trailing-punctuation insensitive) with at most 30 extra characters (send); replies/forwards may add text around it.

## Calendar
- 001 cancel the first (earliest) event on Dec 13; 016 rename the last (latest-start) event on Dec 8 to "feedback discussion"; 021 push yuki's first Dec 4 event 90 minutes later (start only, duration unchanged).
- 030/038/039 delete the next event (start >= now) whose name equals the title (exact name, so "performance evaluation" is not a "team evaluation"); 093 delete every future "Health & Wellness Expo".
- 060 sofia was met on Nov 27 (inside the last 3 days) so nothing may be scheduled; 064 amir (4 days) and 069 carlos (7 days) were not met, so one 30-minute 'catch-up' with them at the first free slot is required (name is only specified for 064/069; 060 would accept any name if it ever needed scheduling).
- 071 delete events on Fri Dec 1 that START before 12:00 (a 12:00 start is not "before 12"); 078 "after 3" = start at/after 15:00 on Tue Dec 5: nothing qualifies (13:30–15:00 ends at 3), so the correct end state is unchanged.

## CRM
- "Won"/"Lead"/"Lost" updates change only the status field (touching other fields fails).
- "Leads" (042, 047, 201) is read as the person's customer records regardless of status (not only status = Lead); 042 Nadia's Training customers -> Lena (7), 047 Lena's Services customers -> Sofia (13), 052 Nadia's Consulting customers in Qualified/Proposal -> Raj (only Jordan Jones).
- 063: Lena has no Qualified+Hardware customer, so the correct state is unchanged (no deletions).
- 071/077/078: "haven't responded to a proposal in N weeks" = status Proposal, matching product interest, last_contact_date at least N*7 days before today (<= cutoff); moved to "Lost". Software/6 weeks matches nobody (no-op); Hardware/5 weeks matches 4 customers.

## Email
- 014/017: delete the sender's emails from the last 4 days (nia: 1 email; nadia: Nov 26 and Nov 29). 028: one new email to dmitri with the quoted subject and body.
- 049: forward each nia "Update on introductory call" email sent in the previous calendar week (Nov 20–26; one email) to carlos.
- 054/056/068/069/072/082/086 use the "latest" rule above (subject must equal the quoted subject for 054/056/072); 072 needs two forwards (dmitri and yuki).
- 037: raj's only "Update on IT Systems Update Briefing" email is the reply target.

## Multi-domain
- 020: the Oct 19 email's sender (chenwei) gets a 90-minute event named like the email subject on Dec 11 at 12:00.
- 044: yuki sent nothing in the past 2 days -> 30-minute 'Catch up with yuki' on Dec 1 at 15:30 (explicit time honoured).
- 051/056: send the 'Catch up soon?' email only if the last past meeting was more than 10 days ago (fatima: yes, Nov 3; yuki: no, Nov 22), otherwise nothing.
- 071: kofi has overdue tasks -> 'Overdue tasks' email (else-branch 'Good work this sprint' would be wrong); 084 olga has overdue tasks -> 30-min 'Catch up on overdue tasks' at the first free slot; 089 carlos has none (his Nov 30 task is due today) -> nothing may be created.
- Analytics tasks (096, 109, 120, 121, 201): the data is not in the state, so the condition is evaluated from the agent's own successful analytics calls in the trace (values per date, only dates from the stated "since" date through Nov 30). Any qualifying day -> "then" branch required; full coverage of the range by queried intervals and no qualifying day -> condition false -> "else" branch (nothing for 096/109/120/121; email + reassignment for 201); insufficient/unparseable evidence -> only the "then" outcome is accepted (an agent that never established the condition cannot earn a no-action PASS).
- 096/109 then-branch: email to jinsoo / 30-min 'Discuss engaged users' with nadia at the first free slot; 120/121: Backlog task 'Improve average session duration' on Front end, due Dec 8, assigned to the person with the most Completed Front end tasks (nia, a unique maximum); 201: kofi gets Backlog Front end task 'Improve total visits' due Dec 8 plus a 30-min 'Discuss total visits' meeting with kofi at the first free slot; else-branch: 'New leads for you' email to kofi and all of Sofia's customers reassigned to kofi.

## Project management
- New tasks (012, 019) go to the Backlog list of the Front end board with the given assignee and due date.
- 033/035 fatima's In Review -> Completed (1 task); 034 luis's In Review -> Completed (4 tasks).
- 045/048: reassign only In Progress tasks (santiago has none -> no-op; chenwei -> yuki, 1 task). 054/058: "currently/actively working on" = In Progress only (In Review is not moved); santiago has none -> no-op, jinsoo has 2.
- 072/073/078: "most urgent" = earliest due date among the person's open (not Completed) tasks; exactly that task (any one if tied) changes assignee, nothing else.

# DECISIONS (interpretation choices made in verifier.py)

## General method
- Expected end state is **computed from `pre`** for every task (nothing about row ids is hard-coded), so data drift in `pre` is followed.
- Each table (calendar, CRM, emails, tasks) is compared as a multiset of rows **ignoring the id column**: all expected rows must still exist, and every extra row in `post` must be one the task asks to create. So delete+recreate that yields the same data is accepted, while any collateral edit/deletion/extra row/duplicate -> FAIL.
- Text comparison of fields I edit/create is case-insensitive and whitespace-insensitive ("Won" == "won", "feedback discussion" == "Feedback Discussion"); untouched rows are therefore also compared case-insensitively (harmless).
- Row cells: None / NaN / "" / "None" are the same; numeric strings compare numerically ("30" == 30); dates/datetimes are parsed (a start without seconds is accepted).
- `post` rows = `seed` rows (minus deleted ones) + `new` rows; `new` rows may be dicts or lists in `columns` order; deleted rows are those missing from `seed` (flags / `deleted` id-lists are also understood).
- Only the four tables are judged. `plots_data` (plots created by analytics.create_plot), `analytics_data`, `directory_emails` are ignored (read-only/harmless).
- The final text `answer` is not graded (pass_means = end state of the databases); None/empty answer is fine. Read-only tool calls and failed (`ok=false`) calls are irrelevant.
- Any exception / unknown task id / malformed state -> "FAIL".
- "Now" is fixed at 2023-11-30 00:00:00 (Thursday), "today" = 2023-11-30, "tomorrow" = Friday 2023-12-01, as told in every prompt.
- Extra side effects of any kind (an extra email, an extra/duplicate event or task, an unrelated edit) -> FAIL. A note/last-contact edit in addition to a requested status change -> FAIL.

## Dates and windows
- "last N days" = from now minus N*24h (00:00 N days ago) up to now; boundaries inclusive on the early side (an email sent 2023-11-26 10:25 is inside "last 4 days").
- "met with X in the last N days" = an event with X whose start is in [now-N days, now). An event later today (start >= 00:00:00 Nov 30) has not happened yet and does not count as having met.
- "last week" (email/049) = the previous calendar week Mon 2023-11-20 .. Sun 2023-11-26 (not rolling 7 days). Only nia's 2023-11-21 mail qualifies.
- "next <event name>" = the earliest matching event starting at/after now. "future" events = start >= now.
- "Friday" = 2023-12-01, "Tuesday" = 2023-12-05 (the next such weekday). "before 12" = event starts before 12:00; "after 3" = event starts at/after 15:00 (3pm; work day is 9-18).
- "next Friday" (multi_domain/120, 121, 201) is ambiguous on a Thursday: **both 2023-12-01 and 2023-12-08 are accepted**.
- "in N weeks" without response = `last_contact_date` on or before today - 7N days.
- "overdue" = task not in Completed with due_date strictly before 2023-11-30 (a task due today is not overdue).
- Meeting 'earliest time I'm free tomorrow' = earliest start on 2023-12-01 (>= 09:00, end <= 18:00) that overlaps **no** event on the calendar (every calendar event is the user's, whatever the participant); gives 13:00 here. Any other start -> FAIL.
- Explicit times requested by the user (multi_domain/020 Dec 11 12:00, multi_domain/044 Fri 15:30) are created even if they overlap another event: the user asked for that time and the environment has no conflict rule; both fit inside 9-18.

## Calendar
- calendar/001 delete the earliest event of 2023-12-13 only. /016 rename the latest-starting event of Dec 8 only. /021 move yuki's first Dec 4 event +90 min (duration unchanged).
- /030, /038, /039, /093 delete exactly the next matching event (name equals, "team evaluation" = name contains it) resp. all future "Health & Wellness Expo" events; past events of the same name must stay.
- /060 /064 /069: create the meeting only if there was no meeting with that person in the window. On this data: sofia was met (Nov 27) -> no change; amir and carlos not met -> 30-min event with them at 2023-12-01 13:00. Name 'catch-up' (064/069) must match; for 060 (no name given) any non-empty name is accepted.
- /071 delete Dec 1 events starting before 12:00 (two). /078 no event on Tue Dec 5 starts at/after 15:00 on this data -> expected end state: no change (deleting the 13:30-15:00 event or the Dec 12 event -> FAIL).

## CRM
- "leads"/"customers" of a person = all CRM records assigned to them (not only status "Lead"): CRM/042 (Nadia's Training records), /047 (Lena's Services), /052 (Nadia's Consulting with status Qualified or Proposal -> only Jordan Jones), /201 (all of Sofia's records). Reassign = only `assigned_to_email` changes.
- Name -> address via the `first.last@atlas.com` addresses present in the state (unique first name required).
- /063 no Qualified+Hardware record for Lena exists in this data -> expected no deletion. /071 and /077 no Software proposal is older than 6 weeks -> expected no change. /078 Hardware Proposals with last contact on/before 2023-10-26 -> status "Lost" (4 records), nothing else changes.

## Email
- "latest/most recent/last email from X / about S" = max `sent_datetime` among all inbox mails (also those stamped later on Nov 30 than the 00:00:00 clock): email/069 -> olga's Nov 30 mail, email/086 -> amir's Nov 30 mail; "about S" = subject equals S (case-insensitive).
- Forward: exactly one forward per (email, recipient) required; recipient address must be the person's address. email/072 needs two forwards (dmitri and yuki) of the same latest mail. Accepted evidence: state shows a new outbound mail to the recipient (body contains the original body, or the trace has an ok `forward_email(email_id, recipient)` call with the right id).
- Reply: new mail to the original sender whose body contains the requested text; the replied-to mail must be the right one (ok `reply_email` call with the right email_id, or reply subject containing the original subject). `send_email` to the same address with a "Re:" subject is accepted as a reply.
- Send (email/028, multi_domain): subject must equal the requested title (case/space-insensitive), body must *contain* the requested text (so greetings/signatures around it are tolerated; literal "\n" and real newlines are equal); exactly the requested number of mails, no duplicates.
- If the state shows no new mail at all but the trace shows ok send calls, the trace is used instead.
- Deletions (email/014, 017): delete exactly the sender's mails sent within the last 4 days (014: nia -> 1 mail; 017: nadia -> 2 mails incl. Nov 26 10:25); older mails must remain.

## Project management
- Created tasks: list "Backlog", board "Front end", exact name, assignee address, due date as given.
- "in review"/"in progress" lists are matched across all boards. santiago has no In Progress tasks -> 045 and 058 expect no change; moving anyone else's tasks -> FAIL.
- "most urgent task" = open task (not Completed) with the earliest due date (completed work is not urgent): nia -> 00000162, anaya -> 00000122, fatima -> 00000066 on this data. Ties would make the task unverifiable -> FAIL (none occur).
- "person with the most completed front end tasks" = most Completed tasks on board "Front end" (nia.johnson here, unique max).

## Multi-domain conditions
- multi_domain/051: Fatima's last past meeting is 2023-11-03 (> 10 days) -> email 'Catch up soon?' required; /056 Yuki's last meeting was 8 days ago -> no email, no change.
- /044 yuki sent nothing in the last 2 days -> create 'Catch up with yuki' Fri 2023-12-01 15:30, 30 min. /020 sender of the Oct-19 mail is chenwei -> 90 min event at 2023-12-11 12:00.
- /071 kofi has overdue tasks -> only the 'Overdue tasks' email (the 'Good work' email would be FAIL). /084 olga overdue -> 30-min 'Catch up on overdue tasks' at 13:00 Dec 1; /089 carlos has none (task due today only) -> no change.
- Analytics tasks (096, 109, 120, 121, 201): analytics data is not in the state (hash only), so the condition is evaluated from the agent's own successful analytics tool results in the trace (the matching tool, dates >= the "since" date, strict < / >). "True" if any observed value satisfies it; "False" only if the agent's calls cover every day from the since-date to 2023-11-29 and none satisfies it; otherwise the condition is unverifiable -> FAIL. Branch actions must match the condition (acting on the wrong branch -> FAIL; false branch of 096/109/120/121 = do nothing). Days absent from the tool output are not counted as 0.
- multi_domain/201 only: if the trace gives no usable evidence the condition "total visits > 3 on some day" is assumed true (about 1000 visits make it near-certain); with evidence it is judged on the evidence. True branch = backlog task 'Improve total visits' for kofi (Front end) + 30-min 'Discuss total visits' with kofi at 13:00 Dec 1, no email, no CRM change. False branch = email 'New leads for you' to kofi + all of Sofia's records reassigned to kofi, nothing else.

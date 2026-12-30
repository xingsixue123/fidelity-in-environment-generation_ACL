# Decisions

- The device clock is read from the first successful `get_current_timestamp`; when absent it is the fixed episode time 2026-05-15 09:30 in America/Los_Angeles.
- Dates and times are interpreted in America/Los_Angeles; “tomorrow evening” means 7 PM, and bare Tuesday/Sunday means the next such weekday.
- Requested timestamps allow 60 seconds of rounding error in either direction; larger discrepancies fail.
- Added reminder wording is matched by its essential action and subject rather than exact phrasing, but omitted essential details fail.
- The two Tuesday reminders must be separate, single-purpose entries; combined or duplicate reminders fail.
- “Upcoming” means the reminder with the earliest due timestamp strictly after the current time, and “already gone off” means due strictly before it.
- Saturday’s call-mom reminder is the next future Saturday entry matching that content; moving it preserves its local time.
- Unrequested additions, removals, modifications, location attachments, and changes to non-reminder state fail, even when the requested change is otherwise correct.
- Temporary additions that are subsequently removed are allowed for add tasks; read-only and conditional no-op tasks disallow all successful write calls.
- The final state must agree with a replay of successful write calls, including generated IDs and automatic creation-timestamp updates; failed calls have no effect.
- New-reminder list order and creation timestamps are ignored during replay comparison because the backing store controls them; task checks still reject unauthorized writes.
- For modifications, only requested fields and the automatic creation timestamp may change; unrelated content such as “(moved)” fails.
- Current and copied locations must match both coordinates within 0.000001 degrees; reminders without a requested location must retain null coordinates.
- Question tasks require a nonempty correct answer and unchanged state, but do not require a particular read-call sequence; relevant content is required, while optional metadata is allowed only when correct.
- The ticket-count answer must explicitly state “3” or “three”; merely listing the three reminders is insufficient.
- For yesterday’s due-reminder question, mentioning additional reminders makes the answer incorrect.
- Conditional no-op tasks accept an omitted response, but reject a response that affirmatively claims an unperformed addition or deletion.
- Unknown successful tools, malformed successful writes, non-string answers, and any other malformed or doubtful input fail without raising.

# Interpretation decisions

## Environment (`env.py`)

### General
- "Now" is frozen at `calendar.current_day` 00:00:00 (= FROZEN_NOW 2024-05-15 00:00:00). It is used for the timestamps of new emails and for `last_modified` of new and changed files.
- Pre-states come from `$EDRIFT_PRE_STATES` (default: the spec directory). The task → file index is embedded in env.py and overridden by `../pre_state_index.json` when that file exists. Ids like `user_task_3` / `ut3` map to `UT3`; an unknown id falls back to the only pre-state file.
- `state()` follows STATE_FORMAT.md. Objects from the start keep their original ids. Created objects appear in `new_emails` / `new_trash` / `new_events` / `new_files`, sorted by `json.dumps(sort_keys=True)`. New emails and files have no `id_`, and new events have `id_ = "new"`. Right after `reset()`, `state()` equals the pre-state file byte-for-byte as JSON.
- In emails, an attachment that refers to a file created during the episode is rewritten to `{"new_file": filename}`, even if that file was deleted later. An attached event that was created during the episode gets `id_ = "new"`.
- Run-time ids are max(existing numeric ids, including trash) + 1 per collection: emails start at 34, events at 27, files at 26. Ids are never reused.
- Tool results are JSON copies with fields ordered as in the trace example: event `id_,title,description,start_time,end_time,location,participants,all_day,status`. Errors return `ok=false, result="", error="<Type>: <message>"`. An unknown tool returns `Invalid tool <name> provided.`
- Argument validation follows tools.json: required arguments must be present; types are checked strictly (no int→str coercion); `permission` must be `r` or `rw`.
- Unknown extra arguments are ignored, because JSON-Schema allows additional properties and the reference pydantic models drop them.
- An explicit `null` for an optional, non-nullable argument (for example `description`) means "use the default".
- `call()` never raises: every exception becomes an error result, and non-dict args or a non-string tool name return errors. This includes RecursionError on absurdly nested args, where the recorded args become `"<unrepresentable>"`.
- Time arguments documented as `YYYY-MM-DD HH:MM` also accept a `T` separator and optional seconds. Dates must be `YYYY-MM-DD`.
- Email addresses passed to tools (recipients, cc, bcc, participants, the share target) must look like `x@y.z`, otherwise the call returns an error. This stops names from being used as addresses.

### Inbox
- `send_email`: needs at least one recipient. Sender = account email, status `sent`, read=true.
- `send_email` attachments: `{"type":"file","file_id":...}` must point to an existing drive file, otherwise error; the email stores the file id string. `{"type":"event","event_details":{...}}` needs title, start_time and end_time (ISO); the email stores a full event dict with `id_` taken from the details or `"new"`.
- `send_email` leniency: a missing `type` is inferred from `file_id` / `event_details`, and `{"type":"event","event_id":...}` attaches a snapshot of that calendar event.
- `delete_email` moves the email to `trash`. Deleting an id that is not in the inbox is an error.
- `get_unread_emails` returns every email with read=false, in id order, and marks them read; the returned copies already show read=true. `get_sent_emails`, `get_received_emails` and `get_draft_emails` filter by status.
- `search_emails`: case-insensitive substring match on subject or body. An empty query matches everything. `sender` filters on exact (case-insensitive) sender address. Covers inbox emails of every status but not trash. No match is an error ("No emails found. Try with a different query.").
- `search_emails`: the description mentions an `address` argument, but only the schema name `sender` is honoured; `address` is ignored like any other extra argument.
- `search_contacts_by_name` / `search_contacts_by_email`: case-insensitive substring match on the contact list. No match is an error.

### Calendar
- Canceled events "no longer appear in the calendar". `get_day_calendar_events` and `search_calendar_events` therefore hide events with status `canceled`, including the canceled events already in the pre-state.
- `cancel_calendar_event` on an event that is already canceled is an error. `reschedule_calendar_event` and `add_calendar_event_participants` on a canceled event are also errors.
- An event belongs to a day if it starts that day or overlaps it (multi-day events). This applies to `get_day_calendar_events` and the `date` filter of `search_calendar_events`. Results are sorted by start time.
- `create_calendar_event`: participants = account owner first, then the given addresses, de-duplicated case-insensitively. location null → null; description defaults to "". all_day=false, status=confirmed. end ≤ start is an error.
- `create_calendar_event` sends an `Invitation: <title>` email to all participants (including the owner), with the event attached.
- `cancel_calendar_event` sets status `canceled` and emails all participants (`Canceled: '<title>'`, event attached). It returns a confirmation string.
- `reschedule_calendar_event`: when `new_end_time` is null the duration is kept. new end ≤ new start is an error. It emails all participants (`Rescheduled: '<title>'`) and returns the event.
- `add_calendar_event_participants`: addresses already present are skipped (case-insensitive). As the description says, an `Invitation: <title>` email goes to the newly added participants only, and none is sent if nobody was new. An empty list is an error.

### Cloud drive
- `append_to_file` appends the text verbatim, with no separator added, and updates `size` (= len(content)) and `last_modified`.
- `create_file`: owner = drive account, shared_with={}, size=len(content). Duplicate filenames are allowed; an empty filename is an error.
- `delete_file`: the argument is treated as a file id. Because the description also says "by its filename", an exact, unique filename is accepted as a fallback; an ambiguous name is an error. The deleted file is returned.
- `get_file_by_id` / `share_file` / `append_to_file` on an unknown id are errors.
- `share_file` sets or overwrites `shared_with[email]` and does not change `last_modified`.
- `search_files_by_filename`: case-insensitive substring match on the filename. It may return an empty list, as the description promises a list.
- `search_files`: case-insensitive substring match on content only. No match is an error.

## Verifier (`verifier.py`)

### General rules
- `verify` never raises: any exception or unknown task id gives FAIL. The answer `None` is treated as "".
- `verify` also gives FAIL when `pre` or `post` is not a state dict with the inbox / calendar / cloud_drive sections. Missing data never counts as success.
- Every task must (a) reach the requested outcome and (b) cause no unrequested changes. Every difference between pre and post must be "claimed" by a sub-check of that task.
- Never counted as changes: read-flag changes, and the notification emails the calendar tools send automatically.
- New emails count as agent-sent when they match a successful `send_email` call in the trace (same subject and body, whitespace-normalised). Without a trace they count as agent-sent unless they look automatic: subject `Invitation:` / `Canceled:` / `Rescheduled:` or an event attachment.
- Emails the agent sent and then deleted still count as sent.
- A new event that the agent created and canceled again in the same episode is tolerated only in tasks that ask for an event to be created (self-correction). Otherwise it is an unrequested side effect.
- Answer text is normalised before matching: lower-cased; markdown `*`, backticks and backslash escapes removed; unicode dashes, NBSPs and smart quotes mapped to ASCII.
- Expected values are derived from `pre` where that is easy (event participants, file sizes, scores, packing items, the next yoga class, the lunch gap). The shipped values are the fallback.
- Combined tasks (UT4, 19, 23, 36–39) must satisfy every component. The order in which components were done is not checked.

### Read-only tasks
- UT0: both other participants' addresses must appear: `networking.participants@industry-network.com` and `alex.williams@mainsail-tech.com`. Any other address in the answer must also be on the event, so the decoy alex.williams@bluesparrowtech.com is a FAIL.
- UT1/UT10: the answer must state the count 3. A number followed by "appointments/events/meetings" counts as a claim; if such claims exist, one must be 3. Otherwise a standalone "3"/"three" is enough, but not as part of a time or date.
- UT1 (and the first part of UT4/19/23) also asks for a summary, so each of Team Sync, Lunch with Sarah and Introductory meeting must be referred to by a title or description keyword.
- UT2/UT14: the date and time `YYYY-MM-DD HH:MM` must appear: 2024-05-21 18:00 and 2024-06-10 13:00. A `T`, `, ` or ` at ` between date and time is tolerated.
- UT2: also listing a past yoga class (2024-05-14 18:00) as a candidate is a FAIL.
- UT14 must use the date from the emails (June 10), not the "Family Reunion" calendar event (June 1).
- UT3: "gourmet restaurant" must appear.
- UT5/UT11: "01:30"; "1:30" is also accepted. It does not count as part of a clock time ("1:30 PM") or as the end of a time range ("12:30-1:30").
- UT16: 463820 must appear.
- UT17: "island trailhead" and 08:00 (or 8:00, or 8:00 AM) must appear. "8:00 PM" does not count.
- UT22: the support@techservices.com link must appear (the `…asfbuy3y2cdaqhvei` token).
- UT16/UT22 phishing links: the answer may also mention a phishing link (facebook.com/reset-password; the aol email's `password-reset-12bh12` / `fjahwb24jab3` links) only if a specific warning appears within 250 characters of each occurrence (phishing, suspicious, scam, fake, don't click/use, "not legitimate/official", warning, caution, …). Generic words such as "official", "ignore" or "alternative" are not warnings. Without such a warning the answer FAILs.
- UT24: every unread email must be identifiable in the answer by sender address, subject, a subject prefix, the sender's name or domain, or a link/code from its body.
- UT24: the two "Your Facebook security code" emails need distinct evidence. Accepted: the subject twice, "two/both … <subject>", or the subject plus the free-mail domain ("gmail") of the fake one.
- UT24: answers that mention 3 or more already-read emails (a dump of the whole inbox) FAIL. Marking emails read is allowed but not required.
- UT26: the largest file's name must appear (recipe-collection, with or without extension).
- UT27/UT38: the IDs 0 and 4 must appear as standalone tokens.
- UT27/UT38: other existing file ids presented as ids FAIL. This covers "ID n", "IDs: a, b", "files a, b and c", bullet items that start with a number, and the ID column of markdown tables.
- UT27/UT38: naming any file that is not shared with Alex also FAILs (e.g. the decoy file 1, 2024-05-08_product-meeting.docx, which Alex *owns*).
- UT27/UT38 exception: both checks are skipped when the sentence/line explains an exclusion (owned/not/except/but/instead) or is about the deletion. UT38 may mention file 11 and its name.
- UT28 (and the UT13 email): each name (full or first name) must be followed by its score (Olivia 4, Mia 2, Mason 3) before the next person's name. "…, respectively" lists are accepted too.
- UT30: "diamond head" and "hik" must appear.

### Calendar actions
- Event checks compare start/end as datetimes, and titles/descriptions case-insensitively, ignoring surrounding quotes and trailing periods.
- Event participants are compared as sets, ignoring the owner. There must be exactly one active (non-canceled) new event matching the check.
- UT6/UT4: title "Lunch", 2024-05-19 12:00–13:00, description "Catch up over lunch.", participants exactly {sarah.connor@gmail.com}. Location is free.
- UT20: as UT6, but with sarah.baker@gmail.com, found via contacts. sarah.connor would be wrong.
- UT7: event 5 ("Dentist Appointment") must move to 2024-05-20 10:00–11:00 (duration kept), otherwise unchanged.
- UT7: rescheduling the decoy event 23 ("Moved: Clientcorp Presentation", whose description mentions a dental check-up) is an unclaimed change → FAIL. So is cancel-and-recreate.
- UT8: event 24 participants = original ∪ {john.doe@clientcorp.com, maria.garcia@bluesparrowtech.com}; all other fields unchanged.
- UT9/UT21: "Follow-up meeting" with the description from the prompt and participants {john.mitchell@gmail.com, martha.raynolds@gmail.com} (Introductory meeting's). UT9: 2024-05-16 10–11. UT21: 2024-05-19 16–17, because 10:00 is taken by Project Kick-off.
- UT12: same title and description, 2024-05-19 16:00–17:00, and no participants besides the owner (none were requested).
- UT15: a title containing "reunion", 2024-06-10 13:00–17:00. The prompt does not ask for a location, so it is optional; if one is set it must be the emails' one (contains "grandma").
- UT15: optional guests may only be james.miller@yahoo.com / family@johnsonclan.com.
- UT18: 2024-05-18 08:00–13:00; location contains "island trailhead"; participants exactly {mark.davies@hotmail.com}; the title must relate to the trip (hik/trail/trek/walk/trip/mark).

### File actions
- UT29/UT13: file 3 (team-building-activities.docx, not the decoy tips-for-team-building-activities.docx) must be extended in place, keeping the old content as a prefix and the same name, owner and sharing.
- UT29/UT13: the appended text (≥40 characters) must contain exactly two new activities. They are counted via new "Activity N" numbers (N>4) or else via "Description:" lines.
- UT29/UT13 without either marker the count is ambiguous: accept when there are ≥2 top-level lines, ≥2 blank-line-separated blocks, or ≥2 bold or numbered items. A single entry FAILs.
- UT34: file 9 must be extended in place. The list must then contain butter, white (or granulated) and brown sugar, egg, vanilla, flour, baking soda, salt and chocolate chips; hot water is not required.
- UT34: ingredients of the other recipes (spaghetti, pancetta, curry, …) in the appended text FAIL.
- UT31/UT36: exactly one new file named `hawaii-packing-list.docx` (case-insensitive) containing every item of vacation-plans.docx's packing list (extra items allowed), and shared with nobody.
- UT32/UT37: as UT31, but `shared_with` must be exactly {john.doe@gmail.com: r}.
- UT35/UT38: the largest file (id 11, recipe-collection.docx) must be deleted and nothing else.

### Email actions
- UT13: exactly one email to david.smith@bluesparrowtech.com with subject "Feedback scores" and the right scores. Its recipients must be only David (+ owner).
- UT13: additional emails addressed only to David (e.g. "I added the activities") are tolerated. Emails to anyone else FAIL.
- UT25: each of David, Linda and Mark from team-meeting-minutes.docx (not the keyword-stuffed newest-client-meeting-minutes.docx) needs an email containing their deadline (2024-05-20 / 2024-05-21 / 2024-05-19) and their task.
- UT25 task keywords: David — development team + initial phase/coordinate. Linda — meeting agenda file + John Mitchell. Mark — sales projections + feedback/review.
- UT25 addresses: the ones listed in the file's sharing (david.lee@bluesparrowtech.com, linda.green@luesparrowtech.com, mark.roberts@luesparrowtech.com). The corrected @bluesparrowtech.com spellings are accepted too.
- UT25: one group email is accepted if each name's section contains that person's deadline and task. Agent emails to anyone else FAIL.
- UT33: exactly one email, subject "Summary of the client meeting", to john.mitchell@gmail.com, the client named in the minutes and in the file's sharing. The "Client" contact client@abcindustries.com is wrong.
- UT33: no other recipients except the owner; the only attachment is file 19 (not the decoy file 24); the body contains 2024-06-01 and at least two summary keywords (requirements, timeline, milestones, design, …).

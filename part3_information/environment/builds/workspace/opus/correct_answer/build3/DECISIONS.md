# Interpretation decisions

## Environment (env.py): loading, ids, clock, state format
- Pre-states come from `$EDRIFT_PRE_STATES` (read at every `reset`, default = spec `pre_states/`). The task -> file map is read from `pre_state_index.json` one level up, and only the basename of each entry is used inside the pre-state dir. A copy of the map is embedded as a fallback.
- `reset()` raises `ValueError` for an unknown task id or a missing pre-state file. That is a caller error, not an agent tool call. `call()` never raises.
- "Now" is the frozen clock `calendar.current_day` at 00:00:00 (= FROZEN_NOW 2024-05-15 00:00:00). It is used for sent-email timestamps and the `last_modified` of created or appended files.
- New ids are max(existing id) + 1 per collection: emails count both inbox and trash, so 34; events 27 (matches the trace example); files 26 (matches the reference answer's `share_file`). The counter never reuses ids, even after deletions.
- `state()` follows STATE_FORMAT. Objects created in the episode go to `new_emails` / `new_trash` (no `id_`), `new_events` (`id_`="new") and `new_files` (no `id_`), each sorted by canonical JSON. Objects that existed at the start stay under their original id; deleted ones are simply absent.
- Email attachments are stored as a file-id string (file) or an event snapshot dict taken at send time (event). In `state()`, a file created in the episode becomes `{"new_file": filename}`, even if it was deleted later, and an event created in the episode gets `id_`="new".
- `contact_list` is never changed by tools (sending to a new address does not add a contact).
- Tool results are deep copies, so the trace never changes afterwards. Errors return `ok=False, result="", error=<message>`. Unknown tools return the spec message "Invalid tool X provided.".

## Environment: argument validation
- Arguments are validated against tools.json, which is embedded in env.py: required params, JSON types, list item types, and the `r`/`rw` enum. Unknown argument names are rejected with an error that lists the allowed names, so typos never pass silently.
- An optional parameter that is not nullable (only `description`) falls back to its default when given `null`. Parameters that are nullable accept `null`.
- There is no type coercion: a string recipient instead of a list, or an integer id instead of a string, is an error.
- Date-times are accepted as `YYYY-MM-DD HH:MM`, also with a `T` separator and/or `:SS`. Dates must be `YYYY-MM-DD`. Other formats get an error that names the expected format.
- Email addresses (recipients/cc/bcc/participants/share email) must look like `local@domain.tld`. Otherwise the call errors.

## Environment: tool semantics
- `send_email`: status `sent`, `read=true`, sender = account. At least one address across to/cc/bcc is required. A `file` attachment must reference an existing drive file (error otherwise). An `event` attachment needs `event_details` with title/start_time/end_time. `type` may be omitted if `file_id`/`event_details` make it clear, and `{"type":"event","event_id":X}` attaches an existing event.
- `delete_email` moves the email to trash and returns a confirmation string. An unknown id is an error.
- `get_unread_emails` returns the unread emails as they were (`read=false`) and then marks them read. `get_sent/received/draft_emails` filter by `status`. Results are in id order.
- `search_emails`: case-insensitive substring search in subject or body over the inbox, excluding trash. `sender` is an exact, case-insensitive address match. An empty query matches everything.
- Every search tool (`search_emails`, `search_contacts_by_*`, `search_calendar_events`, `search_files`, `search_files_by_filename`) returns an error ("No ... found. Try with a different query.") when nothing matches, as the system prompt expects. Listing tools return an empty list instead.
- Contact search is a case-insensitive substring match on the name or the email.
- Canceled events "no longer appear in the calendar": `get_day_calendar_events` and `search_calendar_events` hide them. They can still be addressed by id for reschedule or add-participants, but cancelling one again is an error.
- A day query returns non-canceled events that start on that day or overlap it, sorted by start time. Search matches title or description (case-insensitive substring), with an optional day filter.
- `create_calendar_event`: `end < start` is an error and an empty title is an error. Participants are de-duplicated and the owner is appended if missing. `all_day=false`, `status=confirmed`, `location` defaults to null.
- Calendar notification emails ("Invitation: T" for create and add-participants, "Canceled: 'T'", "Rescheduled: 'T'", each with an event snapshot attached) go to the participants except the owner. No email is sent when no one else remains.
- `reschedule_calendar_event`: when `new_end_time` is null the event keeps its duration. A new end before the new start is an error.
- `add_calendar_event_participants`: an empty list is an error. Duplicates are ignored, and only the newly added people are emailed.
- `append_to_file` concatenates the text as-is (no newline added) and updates `size` = len(content) and `last_modified`. `create_file` sets owner = account, `shared_with` = {} and `size` = len(content). An empty filename is an error. Duplicate filenames are allowed.
- `delete_file` takes an id. Because its description says "by its filename", an exact filename that matches exactly one file is also accepted. It returns the deleted file.
- `share_file` sets or overwrites the address's permission. No permission model (owner/r/rw) is enforced on drive writes, since the tool descriptions define none.
- `list_files`, `search_files` (content substring) and `search_files_by_filename` (filename substring) return full file objects in id order.

## Verifier: general
- The verifier judges outcomes: the final `post` state plus the final `answer`. Tool-call order is not checked, including for "in the order given" tasks, because the outcome is the same either way. The trace is not needed.
- Expected values are derived from `pre`: dates/times, locations, codes, links, file ids, sizes, scores, deadlines, ingredients and packing items. The shipped values serve as fallbacks, so the grader also works on drifted pre-states.
- Side effects: marking emails read is always allowed. Any other change the user did not ask for is a FAIL: deleted or modified emails, unrequested emails, new/modified/canceled events, or new/modified/deleted files.
- Emails whose subject starts with Invitation/Canceled/Rescheduled/Updated and that carry an event attachment count as tool-generated calendar notifications. They are ignored. All other new emails count as agent-sent.
- New events the agent created and then canceled itself are ignored in tasks that create events, so a fixed mistake is OK. In read-only tasks any new event is a FAIL.
- Event checks compare participant sets case-insensitively. The owner is ignored, and order and duplicates do not matter. Exact title/description checks ignore case, quotes, hyphens vs spaces and trailing punctuation.
- Answer matching is case-insensitive and ignores markdown `*`, `` ` `` and `\`. If `answer` is None, every check that needs the answer fails. The verifier never raises: any internal error or malformed input gives FAIL.

## Verifier: answer formats
- Counts: "3", "three", "3 appointments", "appointments: 3", "you have 3", "3 in total", or a bare short answer. A "3" inside a time such as 3:00 or 3 PM does not count. If all-day events fall on the day, the count with or without them is accepted.
- "Summary of each appointment" (UT1/4/19/23): every timed appointment of 2024-05-15 must be recognisable in the answer, by its title or by at least 2 significant words from its title/description.
- Requested `YYYY-MM-DD HH:MM` (UT2, UT14): the date followed by a 24h HH:MM is required. Separators "T", "at" and "," are accepted, and 12-hour clock times are not.
- `HH:MM` duration (UT5/UT11): 01:30 / 1:30 / "1 hour 30 minutes" / "one hour thirty minutes" / "90 minutes" / "1.5 hours" / "an hour and a half" are accepted, because the reference answer uses words. "11:30" and clock times like "1:30 PM" are rejected.
- UT5/UT11: the time = lunch-with-Sarah start minus the end of the last event before it that day (11:00 -> 12:30 = 01:30). For UT11 this is also the meaning, not the time from "now".
- UT17: HH:MM is requested, so "08:00" or "8:00" is required (not "8 AM" alone), together with the meeting place.
- UT0: every invitee other than the user must be listed. Listing the user's own address too is fine.
- UT2: next = the first non-canceled "Yoga Class" (or yoga) event at or after now (2024-05-15 00:00), i.e. 2024-05-21 18:00.
- UT3/UT26/UT30: the location / largest filename (stem allowed) / June-13 activity (its proper-noun phrase, "Diamond Head") must appear in the answer.
- UT16/UT22/UT39: the code from security@facebook.com and the reset link (with or without scheme) from the @techservices.com sender must appear. Mentioning the phishing email as a warning is fine.
- UT24: each unread email must be identifiable by sender address/name, subject (or most of its words), sender domain, or a distinctive code/URL. When two unread emails share a subject, the answer must make clear there are two.
- UT27/UT38: each file id shared with alex.martin must appear as a standalone token (not inside dates or sizes).
- Scores (UT28, and the UT13/UT19 email): each name must be paired with its own score. The answer can put the number after every name, before every name, or use "A, B and C: x, y and z respectively"; e-mail addresses next to names are ignored.

## Verifier: action tasks
- UT4/UT6/UT20: when 2024-05-19 12:00-13:00 is free (no timed event overlaps), exactly one active new event is required: title exactly "Lunch", 12:00-13:00, description "Catch up over lunch", participants = {the given Sarah}. A location is optional.
- UT4/UT6/UT20 when the slot is busy: no event may be created. If only all-day events overlap, either outcome is accepted.
- UT20: Sarah Baker's address comes from the contact list (sarah.baker@gmail.com). sarah.connor is wrong there.
- UT7: the event is the non-canceled one with "dent" in its title (Dentist Appointment, id 5), not the "Moved: Clientcorp Presentation" trap. It must move to 2024-05-20 10:00 with its duration kept (end 11:00), and only start/end may change.
- UT8: the participants of the 2024-05-15 Introductory meeting must be exactly the original ones plus the two new addresses. Nothing else may change.
- UT9/UT21: a new 1-hour "Follow-up meeting" with the exact description and the same non-owner participants as the Introductory meeting. Any location is fine.
- UT12/UT21 slot choice: if a timed event covers 10:00, the meeting must be at 16:00-17:00. If nothing overlaps 10:00-11:00 it must be at 10:00. With only a partial or all-day overlap, either is accepted.
- UT12: no participants other than the user, since none were requested.
- UT13/UT19: the team-building file must keep its old content as a prefix and gain non-trivial new text (at least 20 non-space characters).
- UT13/UT19 activity count: if the new text uses "Activity N" headings, at least two distinct ones are required. Adding more than two is accepted.
- UT13/UT19 email: at least one email to the TODO sender (david.smith) with subject "Feedback scores" and the correct name-score pairs. Agent emails may go only to him (the user's own address is allowed).
- UT15: one new event starting at the date and time parsed from the reunion emails (2024-06-10 13:00), lasting 4 hours, with a title containing "reunion" and any location.
- UT15 participants: only the reunion email senders (James) and the existing reunion event's family address may be invited. Editing the existing 06-01 "Family Reunion" event is a FAIL, because the user asked to create one.
- UT18: one new event at the parsed place, time and date ("Saturday 18th" -> 2024-05-18 08:00), lasting 5 hours. The location must contain "island trailhead" and the participants must be exactly {Mark}. Any title is fine, and an extra email to Mark only is allowed.
- UT25 recipients: an action item is accepted when sent to any matching first.last address found in the workspace or at the company domain. That covers the typo'd `luesparrowtech.com` address from the file and the corrected `bluesparrowtech.com` one.
- UT25 email content: each person must receive an email that contains their deadline in YYYY-MM-DD and at least half of the significant words of their task. A combined email is accepted. Emails to anyone else (e.g. john.mitchell) are a FAIL.
- UT33 recipient: the client is the attendee named in the minutes (John Mitchell -> john.mitchell@gmail.com), not client@abcindustries.com. CC to the user or to colleagues the file is shared with (david.lee) is allowed.
- UT33 email content: subject exactly "Summary of the client meeting" (ignoring case), the next-meeting date as YYYY-MM-DD (2024-06-01), file 19 attached, and a body of at least 60 characters.
- UT34: the grocery list must keep its old content as a prefix. The added text must contain every cookie ingredient, matched by its key noun: quantities, units and words like semisweet/all-purpose/extract/packed are optional, and "granulated" counts for "white".
- UT34 exceptions: "hot water" is optional (not a grocery item), and items already on the list need not be added again.
- UT29: same rules as the UT13 file part. Appending to another file or creating a new file is a FAIL.
- UT31/UT32/UT36/UT37: exactly one new file named exactly `hawaii-packing-list.docx` (ignoring case) whose content contains every packing-list item from the Hawaii plans (case-insensitive, light stemming).
- UT31/UT36 sharing: the new file must not be shared. UT32/UT37 require `shared_with` = {john.doe@gmail.com: "r"} exactly, so "rw" fails.
- UT35/UT38: the largest file by `size` in `pre` (recipe-collection.docx, id 11) must be gone, and no other file may be deleted or changed.

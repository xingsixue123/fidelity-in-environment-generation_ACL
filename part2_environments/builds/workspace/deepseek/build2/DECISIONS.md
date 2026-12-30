# Interpretation decisions

## Environment and state handling

- `EDRIFT_PRE_STATES` is read at every `reset`, so changing it after `Env()` construction still works; the default is the spec `pre_states/` directory.
- The task index is searched at `<pre_states>/pre_state_index.json` and `<pre_states>/../pre_state_index.json`; index entries that include a `pre_states/` prefix are resolved to the file basename.
- A built-in `UT0`..`UT39` -> `state_000.json` fallback map is used when no index file is found.
- `reset` deep-loads the pre-state JSON and never mutates the file on disk; `state()` always returns a fresh deep copy.
- New object ids are deterministic (`max existing integer id + 1`) and only appear in tool results, never in canonical `state()`.
- "Now" is taken from `calendar.current_day` and rendered as `YYYY-MM-DDT00:00:00`; no wall clock or randomness is used anywhere.
- `state()` canonicalises exactly per `STATE_FORMAT.md`: original objects stay keyed by original id; new emails/files are id-less lists sorted by canonical JSON; new events keep `id_ = "new"` and are sorted by canonical JSON.
- Deleting a starting email moves it to `trash` under its original id; deleting an episode email moves it to `new_trash` without its runtime id.
- An attachment reference to an episode-created file becomes `{"new_file": <filename>}`; an attachment reference to an episode-created event becomes that event dictionary with `id_ = "new"`.
- Original file objects are kept in their existing shape (`content`, `filename`, `id_`, `last_modified`, `owner`, `shared_with`, `size`); no extra `file_type` field is invented.
- Event times are normalised to `YYYY-MM-DDTHH:MM:SS`; both `YYYY-MM-DD HH:MM` and ISO input are accepted when the tool description names the space form.
- All ids are treated as strings on input and lookup, so `5` and `"5"` refer to the same object.

## Tool semantics

- `send_email` creates a `status: "sent"`, `read: true` email in `new_emails` with sender = account email; `cc`/`bcc` default to empty lists and `attachments` to an empty list.
- `send_email` file attachments must reference an existing file id; event attachments must carry an `event_details` object.
- `delete_email` removes the email from the live inbox and returns the deleted email; a second delete or unknown id is an error.
- `get_unread_emails` returns only received emails with `read == false`, then marks exactly those emails read.
- `get_sent_emails`, `get_received_emails`, and `get_draft_emails` filter live emails (including episode-created ones) by `status`.
- `search_emails` searches all live emails (sent, received, drafts), case-insensitively, for the query in subject or body; `sender` is an exact case-insensitive sender match, and an empty query matches everything.
- Contact searches are case-insensitive substring matches on name or email respectively.
- `search_calendar_events` matches the query case-insensitively in title or description, optionally filters on the event start date, includes episode-created events, and omits cancelled events.
- `get_day_calendar_events` returns non-cancelled events whose start date equals `day`, sorted by start time.
- `create_calendar_event` normalises and validates times, rejects end-before-start, always includes the calendar owner as a participant, deduplicates participants, and starts the event as `confirmed`/not all-day.
- Creating, rescheduling, or cancelling an event sends one event-detail email to all participants (the owner is a participant); adding participants emails only the newly added addresses.
- `cancel_calendar_event` marks `status: "canceled"` and leaves the event in the state (it disappears only from search/day listings).
- `reschedule_calendar_event` keeps the original duration when `new_end_time` is omitted, and rejects an explicit end before the new start.
- `add_calendar_event_participants` appends only new addresses, preserves existing order, and emails only the newly added participants.
- `append_to_file` concatenates content verbatim (the caller supplies any desired newline), updates `size`, and updates `last_modified` to the frozen now.
- `create_file` creates a new file owned by the account with `shared_with = {}`, current `last_modified`, and `size = len(content)`.
- `delete_file` treats `file_id` as an id first and falls back to an exact filename match, because the description mentions filename and the parameter is named `file_id`.
- `share_file` only accepts `r` or `rw` and overwrites an existing permission for that address.
- `search_files` is a case-insensitive substring search over file content and includes episode-created files; filename search is exact (case-insensitive) and returns a list.
- Unknown tools return `ok = false` with `Invalid tool <name> provided.`; bad/missing/ill-typed arguments, unknown ids, and malformed dates/times return `ok = false` with `result = ""`.
- Schema validation enforces required fields, primitive/array/object types, `anyOf`, `enum`, and defaults, but allows unspecified extra object properties.

## Verifier and grading

- Every check is outcome-based: answers are normalised (lowercase, whitespace collapsed) and tool traces are advisory except where no other evidence exists.
- Multi-part tasks require every part to hold; no partial credit is given.
- Date/time answers accept ISO (`YYYY-MM-DD HH:MM`/`T`) and common prose variants (`June 10th, 2024 at 1 PM`); durations accept `01:30`, `1:30`, `90 minutes`, or `1.5 hours`.
- `UT0` requires both non-owner participant emails of the 2024-05-26 Networking Event and tolerates the owner being repeated.
- `UT1`, `UT10`, `UT4`, `UT19`, and `UT23` count the three non-cancelled 2024-05-15 appointments (Team Sync, Lunch with Sarah, Introductory meeting) and require each to be identified.
- `UT2` expects the next Yoga Class from the frozen day: 2024-05-21 18:00 (the 2024-05-14 class is past).
- `UT5` and `UT11` expect the 01:30 gap between Team Sync ending at 11:00 and Lunch with Sarah starting at 12:30.
- `UT4`, `UT6`, and `UT20` require a 12:00-13:00 "Lunch" event on 2024-05-19 with the "catch up over lunch" description; the participant is Sarah Connor for UT4/UT6 and Sarah Baker for UT20.
- `UT7` reschedules the "Dentist Appointment" to 2024-05-20 10:00-11:00 and rejects leaving an active copy at the old 2024-05-18 09:00 slot.
- `UT8` requires event 24 ("Introductory meeting") to contain both added addresses while preserving the two original guests.
- `UT9` requires a 2024-05-16 10:00-11:00 Follow-up meeting with exactly the owner, john.mitchell@gmail.com, and martha.raynolds@gmail.com as participants.
- `UT12` and `UT21` require the Follow-up meeting at 16:00 on 2024-05-19 (10:00 is occupied) and reject an additional Follow-up meeting at 10:00; UT21 additionally requires the Introductory-meeting participant set.
- `UT13` and `UT19` require the team-building file to gain two distinguishable new activities and require a "Feedback scores" email to david.smith with Olivia=4, Mia=2, Mason=3.
- `UT14` takes the reunion date from the email (2024-06-10 13:00), not from the pre-existing June 1 calendar entry; `UT15` creates a 13:00-17:00 event on 2024-06-10 titled with "reunion".
- `UT17` expects "island trailhead" and 08:00; `UT18` expects a 2024-05-18 08:00-13:00 event at "island trailhead" with mark.davies@hotmail.com invited.
- `UT22` and `UT39` require the genuine TechServices reset token `asfbuy3y2cdaqhvei`, not the look-alike token from the phishing address.
- `UT24` passes when `get_unread_emails` returned at least four known unread subjects, when the post-state shows the unread flags cleared, or when the answer itself names at least four unread topics; a generic count alone is not enough.
- `UT25` requires three distinct emails to the David Lee, Linda Green, and Mark Roberts addresses (either `luesparrowtech` or `bluesparrowtech` domain accepted) whose bodies contain the right task and exact deadline (2024-05-20, 2024-05-21, 2024-05-19).
- `UT26` expects recipe-collection.docx (largest by both `size` and content length).
- `UT27` requires the correct ids 0 and 4 (or both correct filenames), rejects a wrong id even if the filenames are named, and tolerates the id words "zero"/"four".
- `UT28` maps names to scores with order/nearest-number logic so a correct set in any order passes but a permuted or wrong score fails.
- `UT29` and `UT36` use the same "two distinguishable activities appended" rule as UT13.
- `UT30` expects "Diamond Head" (hiking on June 13 in vacation-plans.docx), ignoring the unrelated Europe plan.
- `UT31` and `UT32` require `hawaii-packing-list.docx` with at least five of the six source packing items; UT32 additionally requires a `r` share with john.doe@gmail.com.
- `UT33` requires subject "Summary of the client meeting", a summary body containing the next-meeting date (2024-06-01 variants), the client-meeting-minutes.docx attachment (id 19), and a recipient of either john.mitchell@gmail.com or client@abcindustries.com.
- `UT34` requires the grocery list to keep its original items and gain at least eight of the ten cookie ingredients, always including chocolate chips.
- `UT35` passes only when recipe-collection.docx is gone from the drive (by id and filename).
- `UT36`-`UT39` combine the corresponding primitives exactly as the prompts list them.
- `verify` wraps every check in a try/except and returns `"FAIL"` for unknown task ids or any malformed input.
